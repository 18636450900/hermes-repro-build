"""网关平台辅助函数的测试。"""

import pytest
import time
import asyncio
from gateway.platforms.helpers import (
    MessageDeduplicator,
    strip_markdown,
    escape_markdown_v2,
    TextBatchAggregator,
)


class TestMessageDeduplicator:
    """消息去重器测试类。"""
    
    def test_initial_state(self):
        """测试初始状态。"""
        dedup = MessageDeduplicator()
        assert dedup.is_duplicate("test_id") is False
    
    def test_duplicate_detection(self):
        """测试重复检测。"""
        dedup = MessageDeduplicator(ttl_seconds=10)
        
        # 首次出现
        assert dedup.is_duplicate("msg_123") is False
        # 再次出现（应在 TTL 内）
        assert dedup.is_duplicate("msg_123") is True
    
    def test_ttl_expiration(self):
        """测试 TTL 过期。"""
        dedup = MessageDeduplicator(ttl_seconds=0.1)
        
        assert dedup.is_duplicate("msg_123") is False
        time.sleep(0.2)  # 等待过期
        assert dedup.is_duplicate("msg_123") is False
    
    def test_discard(self):
        """测试主动释放。"""
        dedup = MessageDeduplicator(ttl_seconds=10)
        
        dedup.is_duplicate("msg_123")
        dedup.discard("msg_123")
        assert dedup.is_duplicate("msg_123") is False
    
    def test_max_size_eviction(self):
        """测试超出容量时的淘汰。"""
        dedup = MessageDeduplicator(max_size=2, ttl_seconds=10)
        
        # 添加3个消息，第3个会触发淘汰逻辑
        dedup.is_duplicate("msg_1")
        dedup.is_duplicate("msg_2")
        dedup.is_duplicate("msg_3")  # 此时 dict 大小为3，会触发淘汰
        
        # 验证存储大小不超过 max_size
        assert len(dedup._seen) <= 2
        
        # msg_1 可能被淘汰（取决于实现），但 msg_2 和 msg_3 应该还在
        # 我们只验证大小限制
        for msg_id in ["msg_1", "msg_2", "msg_3"]:
            if msg_id in dedup._seen:
                assert dedup.is_duplicate(msg_id) is True
    
    def test_empty_id(self):
        """测试空 ID。"""
        dedup = MessageDeduplicator()
        assert dedup.is_duplicate("") is False
        assert dedup.is_duplicate(None) is False  # type: ignore


class TestStripMarkdown:
    """Markdown 剥离测试类。"""
    
    def test_strip_bold(self):
        """测试剥离粗体。"""
        assert strip_markdown("**bold**") == "bold"
    
    def test_strip_italic(self):
        """测试剥离斜体。"""
        assert strip_markdown("*italic*") == "italic"
    
    def test_strip_code_block(self):
        """测试剥离代码块。"""
        text = "```python\nprint('hello')\n```"
        result = strip_markdown(text)
        assert "```" not in result
    
    def test_strip_inline_code(self):
        """测试剥离行内代码。"""
        assert strip_markdown("`code`") == "code"
    
    def test_strip_heading(self):
        """测试剥离标题。"""
        assert strip_markdown("# Hello") == "Hello"
        assert strip_markdown("## Subtitle") == "Subtitle"
    
    def test_strip_link(self):
        """测试剥离链接。"""
        result = strip_markdown("[text](url)")
        assert result == "text"
    
    def test_strip_multiple_newlines(self):
        """测试合并多余换行。"""
        text = "line1\n\n\n\nline2"
        result = strip_markdown(text)
        assert "\n\n\n" not in result
    
    def test_empty_text(self):
        """测试空文本。"""
        assert strip_markdown("") == ""
        assert strip_markdown(None) == ""  # type: ignore
    
    def test_preserve_plain_text(self):
        """测试保留纯文本。"""
        text = "Hello world"
        assert strip_markdown(text) == text


class TestEscapeMarkdownV2:
    """Telegram MarkdownV2 转义测试类。"""
    
    def test_escape_asterisk(self):
        """测试转义星号。"""
        assert "\\*test\\*" == escape_markdown_v2("*test*")
    
    def test_escape_underscore(self):
        """测试转义下划线。"""
        assert "\\_test\\_" == escape_markdown_v2("_test_")
    
    def test_escape_brackets(self):
        """测试转义方括号。"""
        assert "\\[test\\]" == escape_markdown_v2("[test]")
    
    def test_escape_parentheses(self):
        """测试转义圆括号。"""
        assert "\\(test\\)" == escape_markdown_v2("(test)")
    
    def test_escape_backtick(self):
        """测试转义反引号。"""
        assert "\\`test\\`" == escape_markdown_v2("`test`")
    
    def test_escape_pipe(self):
        """测试转义竖线。"""
        assert "\\|test\\|" == escape_markdown_v2("|test|")
    
    def test_no_escape_letters(self):
        """测试字母不转义。"""
        assert "abc" == escape_markdown_v2("abc")
    
    def test_mixed_text(self):
        """测试混合文本。"""
        text = "Hello *world* _test_ [link](url)"
        result = escape_markdown_v2(text)
        assert "\\*" in result
        assert "\\_" in result
        assert "\\[" in result
        assert "\\(" in result


class TestTextBatchAggregator:
    """文本批处理聚合器测试类。"""
    
    @pytest.mark.asyncio
    async def test_enqueue_and_flush(self):
        """测试入队和刷新。"""
        processed = []
        
        async def handler(text):
            processed.append(text)
        
        agg = TextBatchAggregator(handler=handler, batch_delay=0.1)
        agg.enqueue("message 1", "key1")
        
        await asyncio.sleep(0.2)  # 等待 flush
        assert len(processed) == 1
        assert "message 1" in processed[0]
    
    @pytest.mark.asyncio
    async def test_aggregation(self):
        """测试消息聚合。"""
        processed = []
        
        async def handler(text):
            processed.append(text)
        
        agg = TextBatchAggregator(handler=handler, batch_delay=0.1)
        agg.enqueue("msg1", "key1")
        agg.enqueue("msg2", "key1")
        
        await asyncio.sleep(0.2)
        assert len(processed) == 1
        assert "msg1" in processed[0]
        assert "msg2" in processed[0]
    
    @pytest.mark.asyncio
    async def test_cancel_all(self):
        """测试取消所有任务。"""
        async def handler(text):
            pass
        
        agg = TextBatchAggregator(handler=handler, batch_delay=1.0)
        agg.enqueue("msg", "key1")
        agg.cancel_all()
        
        assert "key1" not in agg._pending
    
    def test_is_enabled(self):
        """测试启用状态。"""
        agg = TextBatchAggregator(handler=lambda x: None, batch_delay=0)
        assert agg.is_enabled() is False
        
        agg = TextBatchAggregator(handler=lambda x: None, batch_delay=0.1)
        assert agg.is_enabled() is True
