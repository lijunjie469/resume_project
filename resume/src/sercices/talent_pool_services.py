from langchain.output_parsers import OutputFixingParser
from src.database.models.filter_info_db_model import FilterDB
from src.database.models.kg_info_db_model import ResumeKnowledgeGraph
from src.database.models.talent_pool_db_model import ResumeInfo_Pydantic
import uuid
from typing import BinaryIO
from datetime import datetime
from dotenv import load_dotenv
from fastapi import UploadFile, HTTPException
# 大模型相关
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
# MinIO相关
from minio import Minio
from minio.error import S3Error
from src.database.models.talent_pool_db_model import ResumeInfo
from src.models.talent_pool_model import ResumeSchema
from pathlib import Path
from src.sercices.kg_info_services import build_knowledge_graph
import os
import io
import cv2
import numpy as np
from PIL import Image
import fitz  # PyMuPDF（用于图片提取 + 人脸检测）
from magic_pdf.data.data_reader_writer import FileBasedDataWriter
from magic_pdf.data.dataset import PymuDocDataset
from magic_pdf.model.doc_analyze_by_custom_model import doc_analyze
from magic_pdf.config.enums import SupportedPdfParseMethod
from magic_pdf.config.make_content_config import DropMode
from typing import Optional, Tuple, Dict
import logging
from docx import Document
import pdfplumber

# #======================================配置==============================================
"""
PDF处理服务模块
核心功能：
1. 从PDF字节流提取纯文本
2. 从PDF字节流提取图片并检测人脸，返回人像字节流
依赖：pdfplumber、PyMuPDF、OpenCV、Pillow
"""
# 配置日志
logger = logging.getLogger(__name__)

load_dotenv()

LOCAL_CONFIG = {
    "temp_image_dir": os.getenv("TEMP_IMAGE_DIR", "./temp_images")  # 临时图片目录
}

# # 路径配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMP_IMAGE_DIR = os.path.join(BASE_DIR, "temp_resume_images")
os.makedirs(TEMP_IMAGE_DIR, exist_ok=True)

# 文件限制
ALLOWED_EXTENSIONS = {"pdf", "docx", "doc", "txt", "md"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

async def get_llm_client() -> ChatOpenAI:
    """获取 LLM 客户端（优先数据库配置，回退 .env）"""
    from src.config.llm_config import get_active_llm_config
    config = await get_active_llm_config()
    return ChatOpenAI(
        model=config["model_name"],
        temperature=0.1,
        api_key=config["api_key"],
        base_url=config["base_url"]
    )

# # MinIO 核心配置
MINIO_CONFIG = {
    "endpoint": os.getenv("MINIO_ENDPOINT", "127.0.0.1:9100"),
    "access_key": os.getenv("MINIO_ACCESS_KEY", "minioadmin"),
    "secret_key": os.getenv("MINIO_SECRET_KEY", "minioadmin"),
    "secure": os.getenv("MINIO_SECURE", "False").lower() == "true",
    "bucket_name": os.getenv("Bucket_Name", "resume-images")

}

# 初始化MinIO客户端
minio_client = Minio(
    MINIO_CONFIG["endpoint"],
    access_key=MINIO_CONFIG["access_key"],
    secret_key=MINIO_CONFIG["secret_key"],
    secure=MINIO_CONFIG["secure"]
)
# 确保存储桶存在
try:
    if not minio_client.bucket_exists(MINIO_CONFIG["bucket_name"]):
        minio_client.make_bucket(MINIO_CONFIG["bucket_name"])
except S3Error as e:
    raise HTTPException(status_code=500, detail=f"MinIO连接失败：{str(e)}")

# 文件类型配置（分图片/PDF/文档）
FILE_CONFIG = {
    "image": {
        "bucket": os.getenv("BUCKET_IMAGE", "images"),
        "extensions": {"jpg", "jpeg", "png", "webp"},
        "max_size": 5 * 1024 * 1024,  # 5MB
        "default_content_type": "application/octet-stream"
    },
    "pdf": {
        "bucket": os.getenv("BUCKET_PDF", "pdfs"),
        "extensions": {"pdf"},
        "max_size": 50 * 1024 * 1024,  # 50MB
        "default_content_type": "application/pdf"
    },
    "document": {
        "bucket": os.getenv("BUCKET_DOCUMENT", "documents"),
        "extensions": {"docx", "doc", "txt", "md"},
        "max_size": 50 * 1024 * 1024,  # 50MB
        "default_content_type": "application/octet-stream"
    }
}


# #========================================上传到Minio=======================================
def upload_portrait_to_minio(portrait_bytes: bytes) -> Optional[str]:
    """
    上传人像图片到MinIO（专用接口）
    参数：
        portrait_bytes: 人像图片字节流
    返回：
        Optional[str]: 人像访问URL
    """
    return upload_file_to_minio(portrait_bytes, "png")


def upload_file_to_minio(file_bytes: bytes, file_suffix: str = "pdf") -> Optional[str]:
    """
    上传字节流到MinIO，并返回访问URL
    参数：
        file_bytes: 待上传的文件字节流（PDF/图片）
        file_suffix: 文件后缀（pdf/png/jpg等）
    返回：
        Optional[str]: 文件访问URL（失败返回None）
    """
    # 空字节流直接返回None
    if not file_bytes:
        logger.warning("❌ 上传数据为空，跳过MinIO上传")
        return None

    try:
        # 1. 生成唯一文件名（UUID避免重复）
        unique_filename = f"{str(uuid.uuid4())}.{file_suffix}"
        bucket_name = MINIO_CONFIG["bucket_name"]

        # 2. 上传文件到MinIO
        minio_client.put_object(
            bucket_name=bucket_name,
            object_name=unique_filename,  # 存储的文件名
            data=io.BytesIO(file_bytes),  # 字节流转为文件对象
            length=len(file_bytes),  # 文件大小（字节）
            content_type=f"application/{file_suffix}" if file_suffix == "pdf" else f"image/{file_suffix}"
        )

        # 3. 构建访问URL
        # 格式：http://MinIO地址/桶名/文件名
        file_url = f"http://{MINIO_CONFIG['endpoint']}/{bucket_name}/{unique_filename}"
        logger.info(f"✅ 文件 {unique_filename} 上传MinIO成功，URL：{file_url}")
        return file_url
    except Exception as e:
        logger.error(f"❌ MinIO文件上传失败：{str(e)}")
        return None


#====================================上传到Minio================================================


#====================================文件提取===============================================
def allowed_file(filename: str) -> bool:
    """校验文件类型"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def validate_file(file: UploadFile, file_type: str) -> tuple[str, int, bytes]:
    """
    校验文件（类型+大小）
    :return: (文件后缀, 文件大小, 二进制内容)
    """
    # 解析文件后缀（兼容多后缀/无后缀场景）
    try:
        file_suffix = Path(file.filename).suffix.lower().lstrip(".")
    except Exception:
        raise HTTPException(status_code=400, detail="文件名格式无效")

    # 校验文件类型
    config = FILE_CONFIG[file_type]
    if file_suffix not in config["extensions"]:
        raise HTTPException(
            status_code=400,
            detail=f"仅支持 {file_type} 格式: {', '.join(config['extensions'])}"
        )

    # 异步读取文件内容（bytes）
    file_content = file.file.read()
    file_size = len(file_content)

    # 校验文件大小
    if file_size > config["max_size"]:
        size_mb = config["max_size"] / 1024 / 1024
        raise HTTPException(
            status_code=400,
            detail=f"{file_type} 文件大小超过限制（最大 {size_mb}MB）"
        )

    # 重置文件指针,使其回到开头（避免后续读取异常）
    file.file.seek(0)
    return file_suffix, file_size, file_content


def generate_unique_filename(prefix: str = "resume") -> str:
    """生成唯一文件名"""
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    unique_id = uuid.uuid4().hex[:8]
    return f"{prefix}_{timestamp}_{unique_id}"


def extract_pdf_markdown(pdf_bytes: bytes) -> str:
    """用 MinerU 提取 PDF 内容为结构化 Markdown，失败时降级为 pdfplumber 纯文本"""
    import tempfile
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            img_dir = os.path.join(tmpdir, "images")
            os.makedirs(img_dir, exist_ok=True)
            image_writer = FileBasedDataWriter(img_dir)

            ds = PymuDocDataset(pdf_bytes, lang='ch')
            if ds.classify() == SupportedPdfParseMethod.TXT:
                infer_result = ds.apply(doc_analyze, ocr=False, lang='ch')
                pipe_result = infer_result.pipe_txt_mode(image_writer, debug_mode=True, lang='ch')
            else:
                infer_result = ds.apply(doc_analyze, ocr=True, lang='ch')
                pipe_result = infer_result.pipe_ocr_mode(image_writer, debug_mode=True, lang='ch')

            md_content = pipe_result.get_markdown(img_dir, drop_mode=DropMode.NONE)

        return md_content
    except Exception as e:
        logger.warning(f"MinerU 解析失败，降级为 pdfplumber 纯文本: {str(e)}")
        return _extract_pdf_text_fallback(pdf_bytes)


def _extract_pdf_text_fallback(pdf_bytes: bytes) -> str:
    """pdfplumber 降级兜底方案"""
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            text = "\n".join([page.extract_text() or "" for page in pdf.pages])
        return "\n".join([line.strip() for line in text.split("\n") if line.strip()])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF文本提取失败：{str(e)}")


def extract_docx_text(docx_bytes: bytes) -> str:
    """提取DOCX文本（段落 + 表格 + 文本框）"""
    import zipfile
    import logging
    _log = logging.getLogger(__name__)
    try:
        from lxml import etree

        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as z:
            xml_content = z.read("word/document.xml")

        nsmap = {
            "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
            "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
            "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
            "wpg": "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup",
            "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
            "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
            "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
            "v": "urn:schemas-microsoft-com:vml",
            "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
        }

        root = etree.fromstring(xml_content)

        # 提取所有文本节点（包括段落、表格、文本框、形状等）
        texts = []
        for t_elem in root.iter():
            # 标准段落文本
            if t_elem.tag == f'{{{nsmap["w"]}}}t':
                text = (t_elem.text or "").strip()
                if text:
                    texts.append(text)

            # 替代内容中的文本（文本框、形状等）
            if t_elem.tag == f'{{{nsmap["mc"]}}}AlternateContent':
                for sub_t in t_elem.iter():
                    if sub_t.tag == f'{{{nsmap["w"]}}}t':
                        text = (sub_t.text or "").strip()
                        if text and text not in texts:
                            texts.append(text)

        result = "\n".join(texts)
        _log.info(f"DOCX提取结果: {len(texts)} 个文本节点, {len(result)} 字符")
        return result
    except Exception as e:
        _log.error(f"DOCX解析异常: {str(e)}")
        raise HTTPException(status_code=500, detail=f"DOCX文本提取失败：{str(e)}")


def extract_doc_text(doc_bytes: bytes) -> str:
    """提取DOC文本（含段落 + 表格）"""
    try:
        doc = Document(io.BytesIO(doc_bytes))
        texts = []

        for para in doc.paragraphs:
            line = para.text.strip()
            if line:
                texts.append(line)

        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    texts.append(row_text)

        return "\n".join(texts)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DOC文本提取失败：{str(e)}")


def extract_txt_text(txt_bytes: bytes) -> str:
    """提取TXT文本"""
    try:
        text = txt_bytes.decode('utf-8', errors='ignore')
        return "\n".join([line.strip() for line in text.split("\n") if line.strip()])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TXT文本提取失败：{str(e)}")


def extract_md_text(md_bytes: bytes) -> str:
    """提取Markdown文本"""
    try:
        text = md_bytes.decode('utf-8', errors='ignore')
        return "\n".join([line.strip() for line in text.split("\n") if line.strip()])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Markdown文本提取失败：{str(e)}")


# #====================================文件提取======================================


# #=====================================人脸图片======================================
def extract_pdf_images(pdf_bytes: bytes, file_unique_name: str) -> list:
    """提取PDF图片（临时保存到本地）"""
    image_paths = []
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        for page_num in range(len(doc)):
            page = doc[page_num]
            img_list = page.get_images(full=True)
            for img_idx, img in enumerate(img_list):
                try:
                    xref = img[0]
                    pix = fitz.Pixmap(doc, xref)
                    if pix.n >= 5:
                        pix = fitz.Pixmap(fitz.csRGB, pix)
                    # 临时保存图片
                    img_filename = f"{file_unique_name}_page{page_num + 1}_img{img_idx + 1}.png"
                    img_save_path = os.path.join(TEMP_IMAGE_DIR, img_filename)
                    pix.save(img_save_path)
                    pix = None
                    image_paths.append({
                        "local_path": img_save_path,
                        "filename": img_filename,
                        "page": page_num + 1,
                        "index": img_idx + 1
                    })
                except Exception as e:
                    continue
        doc.close()
        return image_paths
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"图片提取失败：{str(e)}")


def extract_portrait_from_pdf_bytes(pdf_bytes: bytes) -> Optional[bytes]:
    """
    从PDF字节流提取含人脸的图片（适配前端上传）
    参数：
        pdf_bytes: 前端上传的PDF字节流
    返回：
        Optional[bytes]: 人像图片字节流（无则返回None）
    """
    try:
        # 1. 初始化人脸检测器
        face_detectors = init_face_detectors()
        if not face_detectors:
            logger.error("❌ 无可用的人脸检测模型")
            return None

        # 2. 打开PDF字节流
        pdf_doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        best_face_img = b""  # 存储最优人脸图片

        # 3. 遍历PDF页面（优先第一页）
        for page_index in range(len(pdf_doc)):
            page = pdf_doc[page_index]
            # 提取当前页所有图片
            image_list = page.get_images(full=True)
            if not image_list:
                continue

            # 4. 遍历页面中的图片
            for img_index, img in enumerate(image_list):
                xref = img[0]
                base_img = pdf_doc.extract_image(xref)
                img_bytes = base_img["image"]

                # 检测人脸
                has_face, _, face_img = detect_face_in_image(img_bytes, face_detectors)
                if has_face:
                    best_face_img = face_img
                    logger.info(f"✅ 在PDF第{page_index + 1}页第{img_index + 1}张图片检测到人脸")
                    # 找到人像后立即退出
                    break

            # 找到人像后退出页面遍历
            if best_face_img:
                break

        # 5. 关闭PDF文档
        pdf_doc.close()

        if best_face_img:
            logger.info("✅ 人像图片提取成功")
            return best_face_img
        else:
            logger.info("✅ 未提取到有效人像图片（PDF中无含人脸的图片）")
            return None
    except Exception as e:
        logger.error(f"❌ 人像提取失败：{str(e)}")
        return None


def init_face_detectors() -> Dict[str, cv2.CascadeClassifier]:
    """
    初始化多模型人脸检测器
    作用：加载多种人脸检测模型，提升不同场景下的检测率
    返回：
        dict: 检测器名称→检测器对象的映射
    """
    detectors = {}
    # 定义人脸检测器路径（正面+侧面）
    cascade_paths = {
        "frontal_default": cv2.data.haarcascades + "haarcascade_frontalface_default.xml",
        "frontal_alt2": cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml",
        "frontal_alt": cv2.data.haarcascades + "haarcascade_frontalface_alt.xml",
        "profile": cv2.data.haarcascades + "haarcascade_profileface.xml"
    }

    # 加载每个检测器
    for name, path in cascade_paths.items():
        detector = cv2.CascadeClassifier(path)
        if not detector.empty():
            detectors[name] = detector
            logger.info(f"✅ 人脸检测器 {name} 加载成功")
        else:
            logger.warning(f"⚠️ 人脸检测器 {name} 加载失败，跳过")

    return detectors


def detect_face_in_image(img_bytes: bytes, detectors: Dict[str, cv2.CascadeClassifier]) -> Tuple[
    bool, Optional[np.ndarray], bytes]:
    """
    检测单张图片中的人脸
    参数：
        img_bytes: 图片字节流
        detectors: 人脸检测器字典
    返回：
        tuple: (是否检测到人脸, 人脸区域信息, 图片字节流)
    """
    try:
        # 1. 读取并转换图片格式
        img_pil = Image.open(io.BytesIO(img_bytes))
        # 统一转为RGB格式（避免通道异常）
        if img_pil.mode != "RGB":
            img_pil = img_pil.convert("RGB")
        # 转为OpenCV格式（PIL的RGB → OpenCV的BGR）
        img_cv = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
        img_h, img_w = img_cv.shape[:2]

        # 2. 过滤非人像特征的图片
        # 最小尺寸过滤（<50px，排除logo/二维码）
        if img_w < 50 or img_h < 50:
            return False, None, b""
        # 比例过滤（人像比例0.6~1.5）
        aspect_ratio = img_w / img_h
        if not (0.6 <= aspect_ratio <= 1.5):
            return False, None, b""

        # 3. 图像预处理
        gray = preprocess_image(img_cv)

        # 4. 多模型人脸检测（优先正面）
        faces = []
        # 优先检测正面人脸
        for detector_name in ["frontal_default", "frontal_alt2", "frontal_alt"]:
            if detector_name in detectors:
                faces = detectors[detector_name].detectMultiScale(
                    gray,
                    scaleFactor=1.02,  # 细粒度缩放，适配小人脸
                    minNeighbors=1,  # 低匹配次数，适配模糊人脸
                    minSize=(20, 20),  # 最小人脸尺寸
                    maxSize=(img_w - 10, img_h - 10)  # 最大人脸尺寸
                )
                if len(faces) > 0:
                    break

        # 兜底检测侧面人脸
        if len(faces) == 0 and "profile" in detectors:
            faces = detectors["profile"].detectMultiScale(
                gray,
                scaleFactor=1.02,
                minNeighbors=1,
                minSize=(20, 20)
            )

        # 5. 检测到人脸则返回结果
        if len(faces) > 0:
            # 选择最大的人脸（简历人像通常是大头照）
            face_areas = [w * h for (x, y, w, h) in faces]
            max_face_idx = face_areas.index(max(face_areas))
            max_face = faces[max_face_idx]
            return True, max_face, img_bytes
        else:
            return False, None, b""
    except Exception as e:
        logger.warning(f"⚠️ 单张图片人脸检测失败：{str(e)}")
        return False, None, b""


def preprocess_image(img_cv: np.ndarray) -> np.ndarray:
    """
    图像预处理函数
    作用：提升小/模糊/暗光人脸的检测率
    步骤：灰度化 → 高斯模糊去噪 → 直方图均衡化
    参数：
        img_cv: OpenCV格式的图像数组
    返回：
        np.ndarray: 预处理后的灰度图
    """
    # 转为灰度图
    gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
    # 高斯模糊去噪（kernel=3x3）
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    # 直方图均衡化（提升对比度）
    gray = cv2.equalizeHist(gray)
    return gray


def upload_to_minio(local_file_path: str, object_name: str) -> str:
    """上传图片到MinIO，返回访问URL"""
    try:
        # 上传文件
        minio_client.fput_object(
            MINIO_CONFIG["bucket_name"],
            object_name,
            local_file_path,
            content_type="image/png"
        )
        # 生成访问URL（永久有效，生产可设置过期时间）
        minio_url = f"http://{MINIO_CONFIG['endpoint']}/{MINIO_CONFIG['bucket_name']}/{object_name}"
        return minio_url
    except S3Error as e:
        raise HTTPException(status_code=500, detail=f"MinIO上传失败：{str(e)}")


# #=====================================人脸图片===========================================================
#
#
#
#
# #=====================================Minio============================================================
def bytes_to_binary_io(content: bytes) -> BinaryIO:
    """将 bytes 转为 BinaryIO 对象（解决类型提示问题）"""
    return io.BytesIO(content)


def upload_minio(
        bucket_name: str,
        object_name: str,
        file_content: bytes,
        content_type: str
) -> None:
    """上传文件到 MinIO（兼容 BinaryIO 类型）"""
    # 核心修复：将 bytes 转为 BinaryIO，解决类型提示问题
    file_obj = bytes_to_binary_io(file_content)
    try:
        minio_client.put_object(
            bucket_name=bucket_name,
            object_name=object_name,
            data=file_obj,  # 传入 BinaryIO 对象
            length=len(file_content),  # bytes 长度（必须）
            content_type=content_type
        )
    except S3Error as e:
        raise HTTPException(status_code=500, detail=f"MinIO 上传失败: {e.message}")


def ensure_bucket_exists(bucket_name: str) -> None:
    """确保 Bucket 存在，不存在则创建"""
    if not minio_client.bucket_exists(bucket_name):
        try:
            minio_client.make_bucket(bucket_name)
        except S3Error as e:
            raise HTTPException(status_code=500, detail=f"创建 Bucket 失败: {e.message}")


def generate_file_url(bucket_name: str, object_name: str, temporary: bool = True, expires: int = 3600) -> str:
    """
    生成文件访问 URL
    :param temporary: 是否生成临时 URL（True=临时，False=永久）
    :param expires: 临时 URL 有效期（秒），默认1小时
    """
    try:
        if temporary:
            # 临时 URL（推荐生产环境，安全）
            return minio_client.presigned_get_object(bucket_name, object_name)
        else:
            # 永久 URL（需 MinIO 配置 Bucket 公开访问）
            protocol = "https" if MINIO_CONFIG["secure"] else "http"
            return f"{protocol}://{MINIO_CONFIG['endpoint']}/{bucket_name}/{object_name}"
    except S3Error as e:
        raise HTTPException(status_code=500, detail=f"生成 URL 失败: {e.message}")


# #=====================================Minio============================================================


# #____________________________________大模型提取__________________________________________________________________

async def parse_resume_text(raw_text: str) -> dict:
    """大模型解析简历文本为结构化数据"""
    llm = await get_llm_client()
    base_parser = JsonOutputParser(pydantic_object=ResumeSchema)
    fixing_parser = OutputFixingParser.from_llm(
        llm=llm,
        parser=base_parser,
        max_retries=2
    )

    # ========================
    #  核心改造：从数据库读取提示词
    # ========================
    try:
        prompt_config = await FilterDB.get(prompt_key="text_prompt")
        template_content = prompt_config.filter_params
    except Exception as e:
        logger.error(f"读取提示词失败：{str(e)}")
        raise HTTPException(status_code=500, detail="提示词配置不存在，请先在后台添加")

    # 构造Prompt
    prompt = PromptTemplate(

        # template="""
        # 严格按照要求解析以下简历文本，提取指定字段并返回JSON格式：
        # {format_instructions}
        # 简历文本：{raw_text}
        # 要求：无数据则返回null，仅返回JSON字符串，无任何多余文字。
        # """,

        template=template_content,
        input_variables=["raw_text"],
        partial_variables={"format_instructions": base_parser.get_format_instructions()}
    )
    # 调用大模型
    input_prompt = prompt.format(raw_text=raw_text)
    raw_response = llm.invoke(input_prompt)
    #提取响应文本并清理空白（核心行）
    response_content = raw_response.content.strip()
    # 解析为结构化数据（字典）
    parsed_data = fixing_parser.parse(response_content)
    return parsed_data


# #===================================大模型提取==========================================


# # ====================== 数据库操作函数 ==================================================
async def save_resume_info(original_filename: str, raw_text: str, avatar_url: str, pdf_url: str, name: str, age: int,
                           phone: str, gender: str, work_years: int, job_intention: str, education: str) -> int:
    # 0. 去重检查：姓名 + 手机号相同视为重复
    if phone:
        existing = await ResumeInfo.filter(
            name=name, phone=phone, is_deleted=False
        ).first()
        if existing:
            logger.info(f"⏭ 跳过重复简历：姓名={name}, 手机号={phone}, 已存在ID={existing.id}")
            return existing.id

    # 1. 抽取实体
    entities = _build_entities_map(name, phone, gender, age, education, work_years, job_intention)

    # 2. 构建知识图谱
    kg_list = build_knowledge_graph(entities)

    """保存简历原始信息"""
    resume = await ResumeInfo.create(
        original_filename=original_filename,
        raw_text=raw_text,
        avatar_minio_url=avatar_url,
        pdf_minio_url=pdf_url,
        name=name,
        age=age,
        phone=phone,
        gender=gender,
        work_years=work_years,
        job_intention=job_intention,
        education=education
    )

    kg_objs = [
        ResumeKnowledgeGraph(
            resume_id=resume.id,
            head=item["head"],
            relation=item["relation"],
            tail=item["tail"]
        )
        for item in kg_list
    ]
    await ResumeKnowledgeGraph.bulk_create(kg_objs)

    logger.info(f"✅ 简历抽取完成：ID={resume.id}, 姓名={resume.name}, 图谱={len(kg_objs)}条")

    return resume.id


def _build_entities_map(name, phone, gender, age, education, work_years, job_intention) -> dict:
    """从已解析字段构建实体字典（供知识图谱用，避免重复调 LLM）"""
    entities = {}
    if name: entities["name"] = name
    if phone: entities["phone"] = phone
    if gender: entities["gender"] = gender
    if age: entities["age"] = age
    if education: entities["education"] = education
    if work_years is not None: entities["work_years"] = work_years
    if job_intention: entities["job_intention"] = job_intention
    return entities


from math import ceil


async def paginate_new_table(page: int = 1, page_size: int = 10):
    """分页查询新表 ResumeInfo 数据"""
    # 参数校验
    page = max(page, 1)
    page_size = max(1, min(page_size, 100))  # 限制页大小范围
    offset = (page - 1) * page_size

    # 1. 查询当前页数据
    new_table_data = ResumeInfo.all().filter(is_deleted=False).offset(offset).limit(page_size)
    formatted_data = await ResumeInfo_Pydantic.from_queryset(new_table_data)

    # 2. 查询新表总条数
    total = await ResumeInfo.filter(is_deleted=False).count()

    # 3. 计算总页数
    total_pages = ceil(total / page_size) if total > 0 else 0

    # 4. 封装返回结果
    return {
        "code": 200,
        "msg": "查询成功",
        "data": formatted_data,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages
        }
    }
# # ====================== 数据库操作函数 ==================================================
