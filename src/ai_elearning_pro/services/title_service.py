"""Điều phối Module 1: phân tích slide → AI đề xuất Title → người dùng duyệt → ghi vào iSpring → kiểm chứng."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime

from ..analyzers.slide_analyzer import brief_deck
from ..analyzers.title_generator import TitleProposal
from ..core.status import Status
from ..infra.backup import make_backup
from ..infra.hashing import sha256_file
from ..readers.ispring_reader import find_project_dir
from ..readers.pptx_reader import read_presentation
from ..writers import ispring_relocate
from ..writers.ispring_title_writer import TitleWriteResult, write_titles
from .project_service import Project

log = logging.getLogger(__name__)


class WriteBlocked(Exception):
    pass


@dataclass
class TitleRow:
    proposal_id: int
    index: int
    ppt_title: str | None
    current: str | None
    title: str
    confidence: float
    reason: str
    status: Status


def _file_locked(path) -> bool:
    """PowerPoint giữ khóa ghi trên file đang mở: thử mở để ghi."""
    try:
        with open(path, "r+b"):
            return False
    except PermissionError:
        return True


class TitleService:
    def __init__(self, threshold: float = 0.75):
        self.threshold = threshold

    def propose(self, project: Project, generator) -> list[TitleRow]:
        content = read_presentation(project.work_pptx)
        briefs = brief_deck(content, project.previews_dir)
        proposals: list[TitleProposal] = generator.generate(briefs)
        db = project.db
        db.conn.execute("DELETE FROM proposal WHERE kind = 'title'")
        db.conn.commit()
        for p in proposals:
            status = Status.PROPOSED if p.confidence >= self.threshold and not p.warnings else Status.NEEDS_REVIEW
            reason = p.reason + (f" [Cảnh báo: {', '.join(p.warnings)}]" if p.warnings else "")
            db.add_proposal(p.index, "title", {"title": p.title, "generator": generator.name},
                            p.confidence, reason, status.value)
        log.info("Đã lưu %d đề xuất Title (%s)", len(proposals), generator.name)
        return self.rows(project)

    def rows(self, project: Project) -> list[TitleRow]:
        slides = {r["idx"]: r for r in project.db.slides()}
        out = []
        for r in project.db.proposals("title"):
            s = slides.get(r["slide_idx"])
            out.append(TitleRow(
                proposal_id=r["id"], index=r["slide_idx"],
                ppt_title=s["title_ppt"] if s else None, current=s["ispring_title"] if s else None,
                title=json.loads(r["value_json"])["title"], confidence=r["confidence"] or 0.0,
                reason=r["reason"] or "", status=Status(r["status"])))
        return out

    def update_title(self, project: Project, proposal_id: int, title: str) -> None:
        db = project.db
        row = db.conn.execute("SELECT value_json FROM proposal WHERE id = ?", (proposal_id,)).fetchone()
        val = json.loads(row["value_json"])
        val["title"] = title
        val["edited"] = True
        db.conn.execute("UPDATE proposal SET value_json = ?, status = ? WHERE id = ?",
                        (json.dumps(val, ensure_ascii=False), Status.CONFIRMED.value, proposal_id))
        db.conn.commit()

    def select_for_auto(self, rows: list[TitleRow], include_review: bool = True,
                        overwrite_existing: bool = True) -> tuple[list[TitleRow], list[TitleRow]]:
        """Chọn dòng để tự động ghi. Trả về (sẽ ghi, bỏ qua)."""
        chosen, skipped = [], []
        for r in rows:
            ok = bool(r.title) and (include_review or (r.status == Status.PROPOSED and r.confidence >= self.threshold))
            if r.current and r.current != r.title and not overwrite_existing:
                ok = False
            if r.current == r.title:
                ok = False                       # đã đúng, không cần ghi lại
            (chosen if ok else skipped).append(r)
        return chosen, skipped

    def auto_fill(self, project: Project, generator, write_supported: bool, include_review: bool = True,
                  overwrite_existing: bool = True, export: bool = True) -> dict:
        """Một lần bấm: AI đề xuất → ghi → kiểm chứng → xuất file mới.

        Mặc định đặt lại TOÀN BỘ Title (theo yêu cầu người dùng): cả slide đã có Title iSpring
        và slide AI chưa chắc chắn. Slide chưa chắc chắn vẫn được báo trong `review` để xem lại.
        """
        rows = self.propose(project, generator)
        chosen, skipped = self.select_for_auto(rows, include_review, overwrite_existing)
        result = None
        if chosen:
            for r in chosen:
                project.db.set_proposal_status(r.proposal_id, Status.CONFIRMED.value)
            result = self.write_confirmed(project, chosen, write_supported)
        out = None
        if export and result is not None and result.verified:
            from .export_service import export_output
            out = export_output(project)
        review = [r.index for r in chosen if r.status == Status.NEEDS_REVIEW or r.confidence < self.threshold]
        return {"written": len(chosen), "skipped": skipped, "review": review, "result": result, "output": out}

    def write_confirmed(self, project: Project, rows: list[TitleRow], write_supported: bool) -> TitleWriteResult:
        """Ghi các dòng người dùng đã xác nhận. Sao lưu trước, kiểm chứng sau."""
        if not write_supported:
            raise WriteBlocked("Phiên bản iSpring Suite trên máy chưa được kiểm chứng cơ chế ghi Title. "
                               "Ứng dụng chỉ ghi với phiên bản đã kiểm chứng (11.25).")
        if not rows:
            raise WriteBlocked("Chưa chọn slide nào để ghi.")
        pptx = project.work_pptx
        if _file_locked(pptx):
            raise WriteBlocked("File làm việc đang được mở trong PowerPoint. Hãy đóng nó rồi thử lại.")
        batch = datetime.now().strftime("title_%Y%m%d_%H%M%S")
        isp_dir = find_project_dir(pptx)
        make_backup([p for p in (pptx, isp_dir) if p], project.backups_dir, batch)
        before = sha256_file(pptx)
        try:
            if ispring_relocate.needs_relocation(pptx):
                ispring_relocate.relocate(pptx, isp_dir)
                project.db.log_write(batch, "relocate", str(pptx), "ok", before, sha256_file(pptx))
            result = write_titles(pptx, {r.index: r.title for r in rows})
        except Exception as e:
            project.db.log_write(batch, "title", str(pptx), "loi", before, None, str(e))
            for r in rows:
                project.db.set_proposal_status(r.proposal_id, Status.ERROR.value)
            raise
        after = sha256_file(pptx)
        for r in rows:
            ok = r.index not in result.mismatches
            project.db.set_proposal_status(r.proposal_id, (Status.WRITTEN if ok else Status.ERROR).value)
        project.db.log_write(batch, "title", str(pptx), "ok" if result.verified else "loi_kiem_chung",
                             before, after, json.dumps(result.written, ensure_ascii=False))
        # cập nhật bảng slide
        from .project_service import ProjectService
        ProjectService(project.root.parent).scan(project)
        return result
