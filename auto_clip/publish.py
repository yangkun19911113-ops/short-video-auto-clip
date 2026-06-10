from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .config import WorkflowConfig
from .utils import AutoClipError, list_videos, read_json, safe_stem


def generate_publish_doc(config: WorkflowConfig) -> Path:
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError as exc:
        raise AutoClipError("缺少 python-docx。请先安装依赖：pip install python-docx。") from exc

    doc = Document()
    styles = doc.styles
    styles["Normal"].font.name = "Arial"
    styles["Normal"].font.size = Pt(11)
    doc.add_heading("发布标题文案话题", level=0)
    doc.add_paragraph(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")

    videos = list_videos(config.paths.source_dir)
    for index, video in enumerate(videos, start=1):
        stem = safe_stem(video)
        assets_file = config.paths.project_dir / f"{stem}.assets.json"
        if not assets_file.exists():
            raise AutoClipError(f"缺少内容资产文件：{assets_file}。请先运行 build。")
        assets = read_json(assets_file)
        publish = assets.get("publish", {})
        doc.add_heading(f"{index}. {Path(video).name}", level=1)
        table = doc.add_table(rows=0, cols=2)
        table.style = "Table Grid"
        rows = [
            ("发布标题", publish.get("title", "")),
            ("发布选题", publish.get("topic", "")),
            ("发布文案", publish.get("copy", "")),
            ("发布话题", " ".join(publish.get("hashtags", []))),
        ]
        for label, value in rows:
            cells = table.add_row().cells
            cells[0].text = label
            cells[1].text = value
        doc.add_paragraph("")

    output = config.paths.output_dir / "发布标题文案话题.docx"
    doc.save(output)
    return output
