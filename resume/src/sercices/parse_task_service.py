"""后台异步解析简历文件，脱离请求生命周期"""
import asyncio
import json
import uuid
import logging
from datetime import datetime
from typing import List

from src.database.models.parse_task_db_model import ParseTask
from src.sercices.talent_pool_services import (
    allowed_file, FILE_CONFIG, validate_file, ensure_bucket_exists,
    upload_minio, generate_file_url, MAX_FILE_SIZE,
    extract_pdf_markdown, extract_docx_text, extract_doc_text,
    extract_txt_text, extract_md_text,
    parse_resume_text, save_resume_info,
    extract_portrait_from_pdf_bytes, upload_portrait_to_minio,
)

logger = logging.getLogger("parse_task")


async def process_files_async(task_id: int, files_data: List[dict]) -> None:
    """
    后台逐份解析简历，更新 ParseTask 进度
    files_data: [{"filename": str, "content": bytes, "suffix": str}, ...]
    """
    task = await ParseTask.get_or_none(id=task_id)
    if not task:
        logger.error(f"任务 {task_id} 不存在")
        return

    task.status = "processing"
    await task.save()

    results = []
    success = 0
    skipped = 0
    failed = 0

    for i, fd in enumerate(files_data):
        filename = fd["filename"]
        content = fd["content"]
        suffix = fd["suffix"]

        try:
            # --- 文件校验 ---
            if not allowed_file(filename):
                failed += 1
                results.append({"filename": filename, "error": "不支持的文件格式", "status": "failed"})
                await _update_task(task, success, skipped, failed, results)
                continue

            # --- 选择配置 ---
            if suffix == "pdf":
                file_type = "pdf"
                bucket_config = FILE_CONFIG["pdf"]
            else:
                file_type = "document"
                bucket_config = FILE_CONFIG["document"]

            # --- 校验 + 上传 MinIO ---
            file_suffix, file_size, file_content = validate_file_direct(
                suffix, content, file_type
            )
            ensure_bucket_exists(bucket_config["bucket"])

            file_object_name = f"{file_type}_{uuid.uuid4()}.{file_suffix}"
            upload_minio(
                bucket_config["bucket"], file_object_name, file_content,
                bucket_config["default_content_type"],
            )
            file_minio_url = generate_file_url(
                bucket_config["bucket"], file_object_name, temporary=False,
            )

            if len(content) > MAX_FILE_SIZE:
                failed += 1
                results.append({"filename": filename, "error": "文件超过10MB", "status": "failed"})
                await _update_task(task, success, skipped, failed, results)
                continue

            # --- 提取文本 ---
            if suffix == "pdf":
                raw_text = extract_pdf_markdown(content)
                portrait_bytes = extract_portrait_from_pdf_bytes(content)
                avatar_url = upload_portrait_to_minio(portrait_bytes) if portrait_bytes else ""
            elif suffix == "docx":
                raw_text = extract_docx_text(content)
                avatar_url = ""
            elif suffix == "doc":
                raw_text = extract_doc_text(content)
                avatar_url = ""
            elif suffix == "txt":
                raw_text = extract_txt_text(content)
                avatar_url = ""
            elif suffix == "md":
                raw_text = extract_md_text(content)
                avatar_url = ""
            else:
                failed += 1
                results.append({"filename": filename, "error": "不支持的文件格式", "status": "failed"})
                await _update_task(task, success, skipped, failed, results)
                continue

            if not raw_text:
                failed += 1
                results.append({"filename": filename, "error": "文件无有效文本", "status": "failed"})
                await _update_task(task, success, skipped, failed, results)
                continue

            # --- LLM 解析 ---
            parsed_data = await parse_resume_text(raw_text)

            # --- 校验：姓名和电话缺一不可 ---
            name = parsed_data.get("name")
            phone = parsed_data.get("phone")
            if not name or not phone:
                failed += 1
                results.append({
                    "filename": filename,
                    "error": "姓名或电话缺失，未录入数据库",
                    "status": "failed"
                })
                await _update_task(task, success, skipped, failed, results)
                continue

            # --- 数据库去重：姓名+电话 ---
            from src.database.models.talent_pool_db_model import ResumeInfo
            existing = await ResumeInfo.filter(
                name=name, phone=phone, is_deleted=False
            ).first()
            if existing:
                skipped += 1
                logger.info(f"跳过重复简历：姓名={name}, 电话={phone}, 已存在ID={existing.id}")
                results.append({
                    "filename": filename,
                    "resume_id": existing.id,
                    "name": name,
                    "status": "skipped",
                    "reason": f"数据库中已存在相同简历 (ID: {existing.id})"
                })
                await _update_task(task, success, skipped, failed, results)
                continue

            # --- 入库 ---
            resume_id = await save_resume_info(
                filename, raw_text, avatar_url, file_minio_url,
                parsed_data["name"], parsed_data["age"], parsed_data["phone"],
                parsed_data["gender"], parsed_data["work_years"],
                parsed_data["job_intention"], parsed_data["education"],
            )

            success += 1
            results.append({
                "filename": filename,
                "resume_id": resume_id,
                "name": parsed_data.get("name"),
                "education": parsed_data.get("education"),
                "job_intention": parsed_data.get("job_intention"),
            })

        except Exception as e:
            logger.error(f"后台解析失败 [{filename}]: {e}")
            failed += 1
            results.append({"filename": filename, "error": str(e), "status": "failed"})

        await _update_task(task, success, skipped, failed, results)

    # 最终状态
    task.success_count = success
    task.skipped_count = skipped
    task.failed_count = failed
    if success > 0 and failed > 0:
        task.status = "partial"
    elif failed == len(files_data):
        task.status = "failed"
        task.error_message = "全部文件解析失败"
    elif skipped == len(files_data):
        task.status = "completed"
        task.error_message = "全部文件已存在，已跳过"
    else:
        task.status = "completed"
    await task.save()
    logger.info(f"任务 {task_id} 完成: success={success}, skipped={skipped}, failed={failed}")


async def _update_task(task: ParseTask, success: int, skipped: int, failed: int, results: list):
    task.success_count = success
    task.skipped_count = skipped
    task.failed_count = failed
    task.results_json = json.dumps(results, ensure_ascii=False, default=str)
    await task.save()


def validate_file_direct(suffix: str, content: bytes, file_type: str):
    """直接从 bytes 校验（跳过 UploadFile 对象）"""
    # 简化校验：只检查基本条件
    if file_type == "pdf":
        if not content or len(content) < 100:
            raise ValueError("PDF 文件内容过小")
    elif file_type == "document":
        if not content or len(content) < 10:
            raise ValueError("文档内容为空")
    return suffix, len(content), content
