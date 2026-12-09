"""Trạng thái xử lý của một đề xuất / một slide (theo Master Prompt mục VII)."""
from enum import Enum


class Status(str, Enum):
    NOT_ANALYZED = "chua_phan_tich"
    ANALYZING = "dang_phan_tich"
    PROPOSED = "da_de_xuat"
    NEEDS_REVIEW = "can_kiem_tra"
    CONFIRMED = "da_xac_nhan"
    WRITTEN = "da_ghi"
    ERROR = "loi"
    UNSUPPORTED = "chua_ho_tro"

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    Status.NOT_ANALYZED: "Chưa phân tích",
    Status.ANALYZING: "Đang phân tích",
    Status.PROPOSED: "Đã đề xuất",
    Status.NEEDS_REVIEW: "Cần người dùng kiểm tra",
    Status.CONFIRMED: "Đã xác nhận",
    Status.WRITTEN: "Đã ghi thành công",
    Status.ERROR: "Lỗi",
    Status.UNSUPPORTED: "Chưa được hỗ trợ",
}
