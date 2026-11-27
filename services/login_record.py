from datetime import timedelta, datetime
from typing import Any

from sqlalchemy import desc, func
from sqlalchemy.sql.elements import ColumnElement

from error import BasicError
from models import db, LoginRecord, User


class LoginRecordServiceError(BasicError):
    pass


def _count_leading_failures(match_column: ColumnElement[Any], match_value: int | str, since: datetime) -> int:
    """Count consecutive failures after the newest success inside the window.

    Rows are ordered by id descending, matching the previous in-Python walk:
    a success ends the streak, and failures older than that success are ignored.
    """
    latest_success_id = db.session.query(LoginRecord.id).filter(
        match_column == match_value,
        LoginRecord.time >= since,
        LoginRecord.success.is_(True),
    ).order_by(desc(LoginRecord.id)).limit(1).scalar_subquery()

    count = db.session.query(func.count(LoginRecord.id)).filter(
        match_column == match_value,
        LoginRecord.time >= since,
        LoginRecord.success.is_(False),
        LoginRecord.id > func.coalesce(latest_success_id, 0),
    ).scalar()
    return int(count or 0)


class LoginRecordService:
    @staticmethod
    def get(_id):
        if _id is None:
            raise LoginRecordServiceError('id is required')
        if type(_id) is not int:
            raise LoginRecordServiceError('id must be an integer')

        return LoginRecord.query.get(_id)

    @staticmethod
    def get_for_user(user):
        if user is None:
            raise LoginRecordServiceError('user is required')

        return LoginRecord.query.with_parent(user).order_by(desc(LoginRecord.id)).all()

    @staticmethod
    def add(user, ip, user_agent, success, reason):
        if user is None:
            raise LoginRecordServiceError('user id required')

        record = LoginRecord(user_id=user.id, ip=ip, user_agent=user_agent,
                             success=success, reason=reason)
        db.session.add(record)
        return record

    @staticmethod
    def count_recent_failures_for_user(user: User, time_span: timedelta) -> int:
        if user is None:
            raise LoginRecordServiceError('user is required')

        return _count_leading_failures(LoginRecord.user_id, user.id, datetime.utcnow() - time_span)

    @staticmethod
    def count_recent_failures_for_ip(ip: str, time_span: timedelta) -> int:
        if ip is None:
            raise LoginRecordServiceError('ip is required')

        return _count_leading_failures(LoginRecord.ip, ip, datetime.utcnow() - time_span)
