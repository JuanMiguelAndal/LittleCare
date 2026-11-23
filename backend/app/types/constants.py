"""
Backend LittleCare Constants & Vocabulary Mapping
Conforms to Specification §5.8 and §5.15
"""

STATUS_LABELS = {
    "parent": {
        "pending": "Pending Approval",
        "confirmed": "Upcoming",
        "in_progress": "In Progress",
        "completed": "Completed",
        "declined": "Declined",
        "cancelled": "Cancelled",
        "no_show": "Missed",
    },
    "doctor": {
        "pending": "Pending",
        "confirmed": "Confirmed",
        "in_progress": "In Progress",
        "completed": "Completed",
        "declined": "Declined",
        "cancelled": "Cancelled",
        "no_show": "No-show",
    },
    "admin": {
        "pending": "Pending",
        "confirmed": "Scheduled",
        "in_progress": "In Progress",
        "completed": "Completed",
        "declined": "Declined",
        "cancelled": "Cancelled",
        "no_show": "No-show",
    },
}
