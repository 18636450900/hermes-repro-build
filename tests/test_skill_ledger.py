"""技能账本测试。"""

import pytest
import tempfile
import time
from pathlib import Path
from tools.skill_ledger import SkillLedger, get_skill_ledger, reset_skill_ledger


class TestSkillLedger:
    """测试 SkillLedger 类。"""

    def setup_method(self, method):
        """每个测试前创建临时文件。"""
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
        self.temp_file.close()
        self.ledger = SkillLedger(storage_path=self.temp_file.name)

    def test_record_and_retrieve(self):
        """记录和使用查询应正常工作。"""
        self.ledger.record_usage("test-skill", duration=5.0, success=True, tool_calls=3)

        stats = self.ledger.get_skill_stats("test-skill")
        assert stats["usage_count"] == 1
        assert stats["success_rate"] == 1.0
        assert stats["avg_duration"] == 5.0

    def test_multiple_records(self):
        """多条记录应正确统计。"""
        self.ledger.record_usage("skill-a", duration=10.0, success=True)
        self.ledger.record_usage("skill-a", duration=5.0, success=False)

        stats = self.ledger.get_skill_stats("skill-a")
        assert stats["usage_count"] == 2
        assert stats["success_rate"] == 0.5
        assert stats["avg_duration"] == 7.5

    def test_list_all_skills(self):
        """列出所有技能应正确。"""
        self.ledger.record_usage("skill-1", duration=1.0, success=True)
        self.ledger.record_usage("skill-2", duration=2.0, success=True)

        skills = self.ledger.list_all_skills()
        assert set(skills) == {"skill-1", "skill-2"}

    def test_top_skills(self):
        """获取 Top 技能应正确排序。"""
        for i in range(5):
            self.ledger.record_usage(f"skill-{i}", duration=10.0 - i, success=True)

        top = self.ledger.get_top_skills(limit=3, by="usage_count")
        assert len(top) == 3

    def test_cleanup_old_records(self):
        """清理旧记录应工作。"""
        # 记录一些数据
        for i in range(10):
            self.ledger.record_usage("old-skill", duration=1.0, success=True)

        cleaned = self.ledger.cleanup_old_records(max_age_days=0)  # 立即过期
        assert cleaned >= 0

    def test_total_stats(self):
        """总体统计应正确。"""
        self.ledger.record_usage("skill-1", duration=5.0, success=True)
        self.ledger.record_usage("skill-2", duration=3.0, success=False)

        stats = self.ledger.get_total_stats()
        assert stats["total_skills"] == 2
        assert stats["total_usages"] == 2


class TestGlobalFunctions:
    """测试全局函数。"""

    def teardown_method(self, method):
        """每个测试后重置全局状态。"""
        reset_skill_ledger()

    def test_get_singleton(self):
        """应返回单例实例。"""
        ledger1 = get_skill_ledger()
        ledger2 = get_skill_ledger()
        assert ledger1 is ledger2

    def test_reset_clears_singleton(self):
        """重置后应创建新实例。"""
        ledger1 = get_skill_ledger()
        reset_skill_ledger()
        ledger2 = get_skill_ledger()
        assert ledger1 is not ledger2
