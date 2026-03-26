from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.sensitive_data import SensitiveDataRule, SensitiveDataAccessLog, SensitiveDataType, SensitiveDataLevel
from app.utils.sensitive_detector import sensitive_detector
from app.models.user import UserRole


class SensitiveDataService:
    """敏感数据服务"""

    @staticmethod
    def detect_sensitive_data(text: str) -> List[Dict[str, Any]]:
        """检测文本中的敏感数据"""
        return sensitive_detector.detect(text)

    @staticmethod
    def mask_sensitive_data(text: str, strategy: str = "default") -> str:
        """对文本中的敏感数据进行脱敏"""
        return sensitive_detector.mask(text, strategy)

    @staticmethod
    def check_access_permission(user_role: UserRole, data_level: SensitiveDataLevel) -> bool:
        """检查用户是否有访问敏感数据的权限"""
        # 只有 SuperAdmin 可以访问所有敏感数据
        if user_role == UserRole.SUPER_ADMIN:
            return True
        # 其他角色的访问权限可以根据实际需求扩展
        return False

    @staticmethod
    def log_access(db: Session, user_id: int, data_type: SensitiveDataType, ip_address: str, is_authorized: bool, status: str):
        """记录敏感数据访问日志"""
        log = SensitiveDataAccessLog(
            user_id=user_id,
            data_type=data_type,
            access_time=datetime.now().isoformat(),
            ip_address=ip_address,
            is_authorized=is_authorized,
            status=status
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    @staticmethod
    def create_sensitive_rule(db: Session, name: str, data_type: SensitiveDataType, pattern: str, 
                             level: SensitiveDataLevel, is_active: bool = True, description: str = None):
        """创建敏感数据规则"""
        rule = SensitiveDataRule(
            name=name,
            data_type=data_type,
            pattern=pattern,
            level=level,
            is_active=is_active,
            description=description
        )
        db.add(rule)
        db.commit()
        db.refresh(rule)
        # 更新检测器规则
        sensitive_detector.add_rule(data_type, pattern, level)
        return rule

    @staticmethod
    def get_sensitive_rules(db: Session, data_type: Optional[SensitiveDataType] = None) -> List[SensitiveDataRule]:
        """获取敏感数据规则"""
        query = db.query(SensitiveDataRule)
        if data_type:
            query = query.filter(SensitiveDataRule.data_type == data_type)
        return query.filter(SensitiveDataRule.is_active == True).all()

    @staticmethod
    def get_access_logs(db: Session, user_id: Optional[int] = None, 
                       data_type: Optional[SensitiveDataType] = None, 
                       is_authorized: Optional[bool] = None) -> List[SensitiveDataAccessLog]:
        """获取敏感数据访问日志"""
        query = db.query(SensitiveDataAccessLog)
        if user_id:
            query = query.filter(SensitiveDataAccessLog.user_id == user_id)
        if data_type:
            query = query.filter(SensitiveDataAccessLog.data_type == data_type)
        if is_authorized is not None:
            query = query.filter(SensitiveDataAccessLog.is_authorized == is_authorized)
        return query.order_by(SensitiveDataAccessLog.access_time.desc()).all()

    @staticmethod
    def generate_alert(db: Session, user_id: int, data_type: SensitiveDataType, ip_address: str):
        """生成未授权访问告警"""
        # 记录告警日志
        log = SensitiveDataService.log_access(
            db=db,
            user_id=user_id,
            data_type=data_type,
            ip_address=ip_address,
            is_authorized=False,
            status="alert"
        )
        # 这里可以添加其他告警机制，如邮件通知、短信通知等
        # 例如：send_alert_email("未授权访问敏感数据", f"用户 {user_id} 尝试访问 {data_type} 数据")
        return log

    @staticmethod
    def process_sensitive_data(db: Session, user_id: int, user_role: UserRole, 
                              text: str, ip_address: str) -> Dict[str, Any]:
        """处理敏感数据，包括检测、权限检查和脱敏"""
        # 检测敏感数据
        detections = SensitiveDataService.detect_sensitive_data(text)
        
        # 检查权限并处理
        has_access = False
        alert_generated = False
        
        if detections:
            # 检查是否有访问权限
            highest_level = max([SensitiveDataLevel(d["level"]) for d in detections])
            has_access = SensitiveDataService.check_access_permission(user_role, highest_level)
            
            if not has_access:
                # 生成告警
                SensitiveDataService.generate_alert(
                    db=db,
                    user_id=user_id,
                    data_type=SensitiveDataType(detections[0]["type"]),
                    ip_address=ip_address
                )
                alert_generated = True
                # 脱敏处理
                text = SensitiveDataService.mask_sensitive_data(text)
            else:
                # 记录授权访问
                for detection in detections:
                    SensitiveDataService.log_access(
                        db=db,
                        user_id=user_id,
                        data_type=SensitiveDataType(detection["type"]),
                        ip_address=ip_address,
                        is_authorized=True,
                        status="success"
                    )
        
        return {
            "original_text": text,
            "detections": detections,
            "has_access": has_access,
            "alert_generated": alert_generated,
            "processed_text": text if has_access else SensitiveDataService.mask_sensitive_data(text)
        }
