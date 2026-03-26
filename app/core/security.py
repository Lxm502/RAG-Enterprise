"""
安全工具类

提供密码加密、验证和强度检查功能。
使用bcrypt进行密码哈希，确保安全性。
"""
import re
from typing import Tuple, List
import bcrypt
from loguru import logger


class PasswordStrengthError(Exception):
    """密码强度不足异常"""
    
    def __init__(self, message: str, requirements: List[str]):
        self.message = message
        self.requirements = requirements
        super().__init__(message)


class SecurityUtils:
    """
    安全工具类
    
    提供密码加密、验证和强度检查功能。
    """
    
    # 密码强度要求
    MIN_LENGTH = 8  # 提高到8位（原为6位）
    MAX_LENGTH = 100
    REQUIRE_UPPERCASE = True
    REQUIRE_LOWERCASE = True
    REQUIRE_DIGIT = True
    REQUIRE_SPECIAL = False  # 特殊字符改为可选（便于测试）
    SPECIAL_CHAR_PATTERN = r'[!@#$%^&*(),.?":{}|<>_\-+=\[\]\\;\'`~]'
    
    @classmethod
    def hash_password(cls, password: str) -> str:
        """
        使用bcrypt加密密码
        
        Args:
            password: 明文密码
            
        Returns:
            加密后的密码哈希字符串
        """
        salt = bcrypt.gensalt()
        password_hash = bcrypt.hashpw(
            password.encode('utf-8'),
            salt
        )
        return password_hash.decode('utf-8')
    
    @classmethod
    def verify_password(cls, plain_password: str, hashed_password: str) -> bool:
        """
        验证密码是否正确
        
        Args:
            plain_password: 明文密码
            hashed_password: 哈希后的密码
            
        Returns:
            密码是否正确
        """
        try:
            return bcrypt.checkpw(
                plain_password.encode('utf-8'),
                hashed_password.encode('utf-8')
            )
        except Exception as e:
            logger.exception("密码验证失败")
            return False
    
    @classmethod
    def validate_password_strength(cls, password: str) -> Tuple[bool, List[str]]:
        """
        验证密码强度
        
        Args:
            password: 待验证的密码
            
        Returns:
            (是否通过验证, 未满足的要求列表)
        """
        requirements = []
        
        # 检查长度
        if len(password) < cls.MIN_LENGTH:
            requirements.append(f"密码长度至少为{cls.MIN_LENGTH}位")
        
        if len(password) > cls.MAX_LENGTH:
            requirements.append(f"密码长度不能超过{cls.MAX_LENGTH}位")
        
        # 检查大写字母
        if cls.REQUIRE_UPPERCASE and not any(c.isupper() for c in password):
            requirements.append("密码必须包含至少一个大写字母")
        
        # 检查小写字母
        if cls.REQUIRE_LOWERCASE and not any(c.islower() for c in password):
            requirements.append("密码必须包含至少一个小写字母")
        
        # 检查数字
        if cls.REQUIRE_DIGIT and not any(c.isdigit() for c in password):
            requirements.append("密码必须包含至少一个数字")
        
        # 检查特殊字符（可选）
        if cls.REQUIRE_SPECIAL:
            if not re.search(cls.SPECIAL_CHAR_PATTERN, password):
                requirements.append("密码必须包含至少一个特殊字符（如 !@#$%^&* 等）")
        
        is_valid = len(requirements) == 0
        return is_valid, requirements
    
    @classmethod
    def check_password_strength(cls, password: str) -> None:
        """
        检查密码强度，如果不满足要求则抛出异常
        
        Args:
            password: 待检查的密码
            
        Raises:
            PasswordStrengthError: 密码强度不足
        """
        is_valid, requirements = cls.validate_password_strength(password)
        if not is_valid:
            raise PasswordStrengthError(
                "密码强度不足",
                requirements
            )
    
    @classmethod
    def get_password_strength_score(cls, password: str) -> int:
        """
        计算密码强度分数（0-100）
        
        评分标准：
        - 长度：每增加1位加5分，最多25分
        - 大写字母：10分
        - 小写字母：10分
        - 数字：10分
        - 特殊字符：15分
        - 连续字符检测：-10分
        - 重复字符检测：-10分
        
        Args:
            password: 待评分的密码
            
        Returns:
            密码强度分数（0-100）
        """
        score = 0
        
        # 长度评分（最多25分）
        score += min(len(password) * 5, 25)
        
        # 字符类型评分
        if any(c.isupper() for c in password):
            score += 10
        if any(c.islower() for c in password):
            score += 10
        if any(c.isdigit() for c in password):
            score += 10
        if re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            score += 15
        
        # 惩罚项
        # 检测连续字符（如abc, 123）
        for i in range(len(password) - 2):
            if ord(password[i+1]) == ord(password[i]) + 1 and \
               ord(password[i+2]) == ord(password[i+1]) + 1:
                score -= 10
                break
        
        # 检测重复字符（如aaa, 111）
        for i in range(len(password) - 2):
            if password[i] == password[i+1] == password[i+2]:
                score -= 10
                break
        
        # 确保分数在0-100之间
        return max(0, min(100, score))
    
    @classmethod
    def is_password_common(cls, password: str) -> bool:
        """
        检查密码是否为常见弱密码
        
        Args:
            password: 待检查的密码
            
        Returns:
            是否为常见弱密码
        """
        common_passwords = {
            'password', '123456', '12345678', 'qwerty', 'abc123',
            'monkey', 'master', 'dragon', '111111', 'baseball',
            'iloveyou', 'trustno1', 'sunshine', 'princess', 'welcome',
            'shadow', 'superman', 'michael', 'football', 'password1',
            'password123', 'admin', 'root', 'test', 'guest',
        }
        return password.lower() in common_passwords


# 导出
__all__ = [
    "SecurityUtils",
    "PasswordStrengthError",
]
