import uuid
import logging
import hashlib
from datetime import datetime
from dotenv import load_dotenv

logger = logging.getLogger(__name__)
from fastapi import UploadFile, File
from fastapi.responses import JSONResponse
from src.sercices.talent_pool_services import allowed_file, FILE_CONFIG, validate_file, ensure_bucket_exists, \
    upload_minio, generate_file_url, MAX_FILE_SIZE, extract_pdf_markdown, extract_docx_text, extract_doc_text, \
    extract_txt_text, extract_md_text, parse_resume_text, save_resume_info, paginate_new_table, \
    extract_portrait_from_pdf_bytes, upload_portrait_to_minio
from src.database.models.parse_task_db_model import ParseTask
from src.database.models.talent_pool_db_model import ResumeInfo
from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, List
import asyncio

# ====================== 全局配置 ======================
load_dotenv()
api_router = APIRouter(prefix="/api/v1")


# ====================== 去重工具函数 ======================
def calculate_file_hash(file_bytes: bytes) -> str:
    """计算文件的 SHA256 哈希值"""
    return hashlib.sha256(file_bytes).hexdigest()


async def check_duplicate_in_batch(files: List[UploadFile]) -> Dict[str, Any]:
    """
    检查本批次上传中的重复文件（通过SHA256）
    返回：{
        "file_hashes": {filename: hash},
        "duplicates": [{"hash": str, "files": [str], "count": int}]
    }
    """
    file_hashes = {}
    hash_to_files = {}

    for file in files:
        content = await file.read()
        file_hash = calculate_file_hash(content)
        file_hashes[file.filename] = file_hash
        file.file.seek(0)

        if file_hash not in hash_to_files:
            hash_to_files[file_hash] = []
        hash_to_files[file_hash].append(file.filename)

    duplicates = [
        {"hash": fh, "files": fnames, "count": len(fnames)}
        for fh, fnames in hash_to_files.items() if len(fnames) > 1
    ]

    return {
        "file_hashes": file_hashes,
        "duplicates": duplicates
    }



async def check_duplicate_in_database(name: str, phone: str) -> Dict[str, Any]:
    """
    检查数据库中是否已存在相同的简历（只通过手机号）
    如果存在多条，返回最新的那条
    """
    if not phone:
        return {"exists": False, "resume_id": None}

    existing_list = await ResumeInfo.filter(
        phone=phone,
        is_deleted=False
    ).order_by("-create_time")

    if existing_list:
        latest = existing_list[0]

        # 如果有多条重复，逻辑删除旧的
        if len(existing_list) > 1:
            old_ids = [r.id for r in existing_list[1:]]
            for rid in old_ids:
                record = await ResumeInfo.filter(id=rid).first()
                if record:
                    await record.delete()

        return {
            "exists": True,
            "resume_id": latest.id
        }

    return {"exists": False, "resume_id": None}




# ====================== 核心接口 ======================
@api_router.post("/resume/batch-parse-and-save", summary="批量简历解析+MinIO存储+人才入库")
async def batch_parse_and_save_resume(
    files: List[UploadFile] = File(...)
):
    """
    批量上传和解析简历
    支持格式：PDF、DOCX、DOC、TXT、MD

    使用方法：
    - 在文件选择框中按 Ctrl+A 全选，或按 Ctrl/Cmd 逐个选择多个文件
    - 一次最多上传 50 个文件

    去重机制：
    1. 文件内容去重（同批次，通过SHA256）
    2. 数据库去重（姓名+电话）
    """
    if not files:
        raise HTTPException(status_code=400, detail="请至少上传一个文件")

    if len(files) > 500:
        raise HTTPException(status_code=400, detail="单次最多上传500个文件")

    # 检查本批次中的重复文件（SHA256）
    batch_dup_check = await check_duplicate_in_batch(files)

    results = {
        "total": len(files),
        "success": 0,
        "failed": 0,
        "skipped": 0,
        "batch_duplicates": batch_dup_check["duplicates"],
        "successful_resumes": [],
        "failed_resumes": [],
        "skipped_resumes": []
    }

    # 记录本批次已处理的文件哈希，避免重复处理
    processed_hashes = set()

    for file in files:
        try:
            file_hash = batch_dup_check["file_hashes"].get(file.filename)

            # 检查是否是本批次的重复文件
            if file_hash in processed_hashes:
                results["skipped"] += 1
                results["skipped_resumes"].append({
                    "filename": file.filename,
                    "reason": "本批次已处理相同内容的文件"
                })
                continue

            # 1. 基础文件校验
            if not allowed_file(file.filename):
                logger.error(f"文件格式不支持: {file.filename}")
                results["failed"] += 1
                results["failed_resumes"].append({
                    "filename": file.filename,
                    "error": "不支持的文件格式，仅支持 PDF、DOCX、DOC、TXT、MD"
                })
                continue

            # 获取文件后缀
            file_suffix = file.filename.rsplit(".", 1)[1].lower()

            # 2. 根据文件类型选择配置
            if file_suffix == "pdf":
                file_type = "pdf"
                bucket_config = FILE_CONFIG["pdf"]
            else:
                file_type = "document"
                bucket_config = FILE_CONFIG["document"]

            # 3. 校验文件
            try:
                file_suffix, file_size, file_content = validate_file(file, file_type)
            except HTTPException as e:
                logger.error(f"文件校验失败: {file.filename}, 原因: {e.detail}")
                results["failed"] += 1
                results["failed_resumes"].append({
                    "filename": file.filename,
                    "error": e.detail
                })
                continue

            ensure_bucket_exists(bucket_config["bucket"])

            # 4. 上传文件到MinIO
            file_object_name = f"{file_type}_{uuid.uuid4()}.{file_suffix}"
            upload_minio(bucket_config["bucket"], file_object_name, file_content, bucket_config["default_content_type"])
            file_minio_url = generate_file_url(bucket_config["bucket"], file_object_name, temporary=False)

            # 5. 读取文件内容（重置指针后读取）
            file.file.seek(0)
            file_bytes = await file.read()
            if len(file_bytes) > MAX_FILE_SIZE:
                logger.error(f"文件超过大小限制: {file.filename}")
                results["failed"] += 1
                results["failed_resumes"].append({
                    "filename": file.filename,
                    "error": "文件超过10MB限制"
                })
                continue

            # 6. 根据文件类型提取文本
            try:
                if file_suffix == "pdf":
                    raw_text = extract_pdf_markdown(file_bytes)
                    portrait_bytes = extract_portrait_from_pdf_bytes(file_bytes)
                    avatar_minio_url = upload_portrait_to_minio(portrait_bytes) if portrait_bytes else ""
                elif file_suffix == "docx":
                    raw_text = extract_docx_text(file_bytes)
                    avatar_minio_url = ""
                elif file_suffix == "doc":
                    raw_text = extract_doc_text(file_bytes)
                    avatar_minio_url = ""
                elif file_suffix == "txt":
                    raw_text = extract_txt_text(file_bytes)
                    avatar_minio_url = ""
                elif file_suffix == "md":
                    raw_text = extract_md_text(file_bytes)
                    avatar_minio_url = ""
                else:
                    raise HTTPException(status_code=400, detail="不支持的文件格式")

                if not raw_text:
                    logger.error(f"文件无有效文本: {file.filename}")
                    results["failed"] += 1
                    results["failed_resumes"].append({
                        "filename": file.filename,
                        "error": "文件无有效文本"
                    })
                    continue
            except HTTPException as e:
                logger.error(f"文本提取失败: {file.filename}, 原因: {e.detail}")
                results["failed"] += 1
                results["failed_resumes"].append({
                    "filename": file.filename,
                    "error": e.detail
                })
                continue

            # 7. 大模型解析简历文本
            try:
                parsed_data = await parse_resume_text(raw_text)
            except Exception as e:
                logger.error(f"LLM解析失败: {file.filename}, 原因: {str(e)}")
                results["failed"] += 1
                results["failed_resumes"].append({
                    "filename": file.filename,
                    "error": f"文本解析失败：{str(e)}"
                })
                continue

            # 校验：姓名和电话缺一不可
            name = parsed_data.get("name")
            phone = parsed_data.get("phone")
            if not name or not phone:
                logger.warning(f"跳过无姓名无电话的简历: {file.filename}")
                results["skipped"] += 1
                results["skipped_resumes"].append({
                    "filename": file.filename,
                    "reason": "姓名或电话缺失，未录入数据库"
                })
                continue

            # 检查数据库中是否已存在（姓名+电话）
            db_dup_check = await check_duplicate_in_database(name, phone)
            if db_dup_check["exists"]:
                logger.warning(f"数据库中已存在相同简历: {file.filename} (姓名: {parsed_data.get('name')}, 电话: {parsed_data.get('phone')})")
                results["skipped"] += 1
                results["skipped_resumes"].append({
                    "filename": file.filename,
                    "reason": f"数据库中已存在相同简历 (ID: {db_dup_check['resume_id']})",
                    "existing_resume_id": db_dup_check["resume_id"],
                    "name": parsed_data.get("name"),
                    "phone": parsed_data.get("phone")
                })
                continue

            # 8. 保存简历信息
            try:
                resume_id = await save_resume_info(
                    file.filename, raw_text, avatar_minio_url, file_minio_url,
                    parsed_data["name"], parsed_data["age"], parsed_data["phone"],
                    parsed_data["gender"], parsed_data["work_years"],
                    parsed_data["job_intention"], parsed_data["education"]
                )

                processed_hashes.add(file_hash)
                results["success"] += 1
                results["successful_resumes"].append({
                    "filename": file.filename,
                    "resume_id": resume_id,
                    "file_type": file_suffix,
                    "parsed_info": parsed_data,
                    "avatar_minio_url": avatar_minio_url,
                    "file_minio_url": file_minio_url,
                    "create_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })
            except Exception as e:
                logger.error(f"保存简历失败: {file.filename}, 原因: {str(e)}")
                results["failed"] += 1
                results["failed_resumes"].append({
                    "filename": file.filename,
                    "error": f"保存失败：{str(e)}"
                })
                continue

        except Exception as e:
            logger.error(f"处理简历失败: {file.filename}, 原因: {str(e)}")
            results["failed"] += 1
            results["failed_resumes"].append({
                "filename": file.filename,
                "error": f"处理失败：{str(e)}"
            })
            continue

    return JSONResponse({
        "code": 200,
        "message": f"批量处理完成：成功 {results['success']} 个，失败 {results['failed']} 个，跳过 {results['skipped']} 个",
        "data": results
    })











# ====================== 数据库去重检查接口 ======================
@api_router.post("/resume/clean-duplicates", summary="清理数据库中的所有重复简历")
async def clean_database_duplicates():
    """
    扫描整个数据库，找出所有重复的简历（相同手机号的多条记录）
    保留最新的记录，删除其他的旧记录
    """
    all_resumes = await ResumeInfo.all().filter(is_deleted=False)

    # 按 name + phone 分组
    resume_groups: dict = {}
    for resume in all_resumes:
        key = (resume.name or "", resume.phone or "")
        if not resume.phone:
            continue
        resume_groups.setdefault(key, []).append(resume)

    duplicate_groups = []
    to_delete_ids = []
    cleaned_count = 0

    for key, resumes in resume_groups.items():
        if len(resumes) > 1:
            sorted_resumes = sorted(resumes, key=lambda x: x.create_time, reverse=True)
            latest = sorted_resumes[0]
            to_delete = sorted_resumes[1:]

            duplicate_groups.append({
                "name": latest.name,
                "phone": latest.phone,
                "total_count": len(resumes),
                "kept_id": latest.id,
                "kept_create_time": latest.create_time.strftime("%Y-%m-%d %H:%M:%S"),
                "deleted_ids": [r.id for r in to_delete],
                "deleted_count": len(to_delete)
            })

            for resume in to_delete:
                to_delete_ids.append(resume.id)
                cleaned_count += 1

    if to_delete_ids:
        await ResumeInfo.filter(id__in=to_delete_ids).update(is_deleted=True)

    return JSONResponse({
        "code": 200,
        "message": f"清理完成：去重 {cleaned_count} 条",
        "data": {
            "cleaned_count": cleaned_count,
            "duplicate_groups_count": len(duplicate_groups),
            "duplicate_groups": duplicate_groups
        }
    })


# ====================== 物理清理接口 ======================
@api_router.post("/resume/physical-clean", summary="物理删除所有已逻辑删除或无姓名/电话的简历")
async def physical_clean_resumes():
    """物理删除 resume_info 表中 is_deleted=True 的记录，以及缺少姓名或电话号码的记录"""
    from tortoise.expressions import Q
    deleted_count = await ResumeInfo.filter(
        Q(is_deleted=True) | Q(name__isnull=True) | Q(name='') | Q(phone__isnull=True) | Q(phone='')
    ).delete()
    return JSONResponse({
        "code": 200,
        "message": f"物理清理完成：删除了 {deleted_count} 条记录",
        "data": {"deleted_count": deleted_count}
    })


# ====================== 异步批量上传接口 ======================
@api_router.post("/resume/upload", summary="异步批量上传简历（后台处理）")
async def async_upload_resumes(files: List[UploadFile] = File(...)):
    """
    接收文件后立即返回 task_id，后台异步解析入库
    支持格式：PDF、DOCX、DOC、TXT、MD
    """
    if not files:
        raise HTTPException(status_code=400, detail="请至少上传一个文件")

    if len(files) > 500:
        raise HTTPException(status_code=400, detail="单次最多上传500个文件")

    # 读取所有文件内容，脱离请求生命周期
    files_data = []
    for f in files:
        content = await f.read()
        suffix = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        files_data.append({
            "filename": f.filename,
            "content": content,
            "suffix": suffix,
        })

    # 创建任务记录
    task = await ParseTask.create(
        status="pending",
        total_files=len(files),
        results_json="[]",
    )

    # 启动后台处理
    from src.sercices.parse_task_service import process_files_async
    asyncio.create_task(process_files_async(task.id, files_data))

    return JSONResponse({
        "code": 200,
        "message": f"任务已创建，共 {len(files)} 个文件，正在后台处理",
        "data": {"task_id": task.id}
    })


@api_router.get("/resume/task/{task_id}", summary="查询异步上传任务状态")
async def get_task_status(task_id: int):
    """查询 ParseTask 的进度和结果"""
    task = await ParseTask.get_or_none(id=task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    import json
    results = json.loads(task.results_json) if task.results_json else []

    return JSONResponse({
        "code": 200,
        "data": {
            "task_id": task.id,
            "status": task.status,
            "total_files": task.total_files,
            "success_count": task.success_count,
            "skipped_count": task.skipped_count,
            "failed_count": task.failed_count,
            "progress": f"{task.success_count + task.skipped_count + task.failed_count}/{task.total_files}",
            "results": results,
            "error_message": task.error_message,
            "create_time": task.create_time.strftime("%Y-%m-%d %H:%M:%S"),
        }
    })


@api_router.get("/", response_model=Dict[str, Any],summary="获取所有简历（分页）")
async def get_all_filters(
        page: int = Query(1, description="页码", ge=1),
        page_size: int = Query(20, description="每页数量", ge=1, le=100)
):
    """获取所有简历（分页）"""
    return await paginate_new_table(page, page_size)


