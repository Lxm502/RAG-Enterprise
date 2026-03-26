from sqlalchemy import Column, Integer, String, Text, Enum, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class SensitiveDataLevel(str, enum.Enum):
    """敏感数据级别"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SensitiveDataType(str, enum.Enum):
    """敏感数据类型"""
    PHONE = "phone"
    EMAIL = "email"
    ID_CARD = "id_card"
    BANK_CARD = "bank_card"
    ADDRESS = "address"
    NAME = "name"


class SensitiveDataRule(Base):
    """敏感数据规则"""
    __tablename__ = "sensitive_data_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    data_type = Column(Enum(SensitiveDataType), nullable=False)
    pattern = Column(Text, nullable=False)  # 正则表达式
    level = Column(Enum(SensitiveDataLevel), nullable=False, default=SensitiveDataLevel.MEDIUM)
    is_active = Column(Boolean, default=True)
    description = Column(Text)


class SensitiveDataAccessLog(Base):
    """敏感数据访问日志"""
    __tablename__ = "sensitive_data_access_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    data_type = Column(Enum(SensitiveDataType), nullable=False)
    access_time = Column(String(50), nullable=False)
    ip_address = Column(String(100), nullable=False)
    is_authorized = Column(Boolean, default=False)
    status = Column(String(50), nullable=False)  # success, denied, alert

    user = relationship("User", backref="sensitive_access_logs")
