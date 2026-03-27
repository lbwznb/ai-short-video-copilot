from enum import Enum


class CameraMovement(str, Enum):
    """镜头运动指令枚举。str 混入使其可直接 JSON 序列化。"""
    STATIC = "static"           # 静止固定
    PUSH_IN = "push_in"         # 推镜头（向前）
    PULL_OUT = "pull_out"       # 拉镜头（向后）
    PAN_LEFT = "pan_left"       # 摇镜（左）
    PAN_RIGHT = "pan_right"     # 摇镜（右）
    TILT_UP = "tilt_up"         # 仰拍上摇
    TILT_DOWN = "tilt_down"     # 俯拍下摇
    ZOOM_IN = "zoom_in"         # 变焦推近
    ZOOM_OUT = "zoom_out"       # 变焦拉远
    TRACKING = "tracking"       # 跟随运动主体
    HANDHELD = "handheld"       # 手持抖动感
    CRANE_UP = "crane_up"       # 升降臂上升
    CRANE_DOWN = "crane_down"   # 升降臂下降


class ApprovalStatus(str, Enum):
    """Human-in-the-loop 审核状态机枚举。"""
    PENDING_REVIEW = "Pending_Review"   # 初始默认状态，等待人工审核
    APPROVED = "Approved"               # 审核通过，可提交生成
    REJECTED = "Rejected"               # 整体否决，需重新生成
    NEEDS_REVISION = "Needs_Revision"   # 需修改后重新审核
