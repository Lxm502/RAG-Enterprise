import re
from typing import List, Dict, Any, Optional
from app.models.sensitive_data import SensitiveDataType, SensitiveDataLevel


class SensitiveDataDetector:
    """敏感数据检测器"""

    # 默认敏感数据规则
    DEFAULT_RULES = {
        SensitiveDataType.PHONE: {
            "pattern": r"1[3-9]\d{9}",
            "level": SensitiveDataLevel.MEDIUM
        },
        SensitiveDataType.EMAIL: {
            "pattern": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}",
            "level": SensitiveDataLevel.MEDIUM
        },
        SensitiveDataType.ID_CARD: {
            "pattern": r"[1-9]\d{5}(18|19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dXx]",
            "level": SensitiveDataLevel.HIGH
        },
        SensitiveDataType.BANK_CARD: {
            "pattern": r"[1-9]\d{12,18}",
            "level": SensitiveDataLevel.HIGH
        },
        SensitiveDataType.ADDRESS: {
            "pattern": r"[省市自治区]?[市州盟]?[区县旗]?[乡镇街道]?[路街巷]?[村组里弄]?[号楼栋]?[单元层户]?",
            "level": SensitiveDataLevel.LOW
        },
        SensitiveDataType.NAME: {
            "pattern": r"[\u4e00-\u9fa5]{2,4}",
            "level": SensitiveDataLevel.LOW
        }
    }

    def __init__(self):
        """初始化敏感数据检测器"""
        self.rules = self.DEFAULT_RULES
        self.compiled_patterns = {}
        self._compile_patterns()

    def _compile_patterns(self):
        """编译正则表达式模式"""
        for data_type, rule in self.rules.items():
            self.compiled_patterns[data_type] = re.compile(rule["pattern"])

    def add_rule(self, data_type: SensitiveDataType, pattern: str, level: SensitiveDataLevel):
        """添加自定义规则"""
        self.rules[data_type] = {
            "pattern": pattern,
            "level": level
        }
        self.compiled_patterns[data_type] = re.compile(pattern)

    def detect(self, text: str) -> List[Dict[str, Any]]:
        """检测文本中的敏感数据"""
        results = []
        for data_type, pattern in self.compiled_patterns.items():
            matches = pattern.finditer(text)
            for match in matches:
                results.append({
                    "type": data_type.value,
                    "value": match.group(),
                    "start": match.start(),
                    "end": match.end(),
                    "level": self.rules[data_type]["level"].value
                })
        return results

    def mask(self, text: str, strategy: str = "default") -> str:
        """对文本中的敏感数据进行脱敏"""
        detections = self.detect(text)
        # 按位置倒序排序，避免替换时影响后续位置
        detections.sort(key=lambda x: x["start"], reverse=True)

        for detection in detections:
            original = detection["value"]
            masked = self._apply_mask(original, detection["type"], strategy)
            text = text[:detection["start"]] + masked + text[detection["end"]:]

        return text

    def _apply_mask(self, value: str, data_type: str, strategy: str) -> str:
        """应用脱敏策略"""
        if strategy == "default":
            if data_type == SensitiveDataType.PHONE.value:
                # 手机号：保留前3后4
                if len(value) >= 7:
                    return value[:3] + "****" + value[-4:]
            elif data_type == SensitiveDataType.EMAIL.value:
                # 邮箱：保留前缀首字符和域名
                parts = value.split('@')
                if len(parts) == 2:
                    username, domain = parts
                    if len(username) > 1:
                        return username[0] + "****@" + domain
            elif data_type == SensitiveDataType.ID_CARD.value:
                # 身份证号：保留前6后4
                if len(value) >= 10:
                    return value[:6] + "****" + value[-4:]
            elif data_type == SensitiveDataType.BANK_CARD.value:
                # 银行卡号：保留前4后4
                if len(value) >= 8:
                    return value[:4] + "****" + value[-4:]
            elif data_type == SensitiveDataType.NAME.value:
                # 姓名：保留姓，其他用*替代
                if len(value) > 1:
                    return value[0] + "*" * (len(value) - 1)
            # 默认脱敏：用*替代
            return "*" * len(value)
        return value

    def get_sensitive_level(self, data_type: SensitiveDataType) -> SensitiveDataLevel:
        """获取敏感数据级别"""
        if data_type in self.rules:
            return self.rules[data_type]["level"]
        return SensitiveDataLevel.MEDIUM


# 全局检测器实例
sensitive_detector = SensitiveDataDetector()
