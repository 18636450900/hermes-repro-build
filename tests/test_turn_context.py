"""单轮对话上下文管理的测试。"""

import pytest
from agent.turn_context import TurnContext, ToolCallResult


class TestToolCallResult:
    """ToolCallResult 测试类。"""
    
    def test_to_dict_with_string_result(self):
        """测试字符串结果转换。"""
        result = ToolCallResult(tool_name="test", result="hello")
        d = result.to_dict()
        assert d["tool_name"] == "test"
        assert d["result"] == "hello"
        assert d["success"] is True
    
    def test_to_dict_with_non_string_result(self):
        """测试非字符串结果转换（应序列化为 JSON）。"""
        result = ToolCallResult(tool_name="test", result={"key": "value"})
        d = result.to_dict()
        assert 'key' in d["result"]
    
    def test_to_dict_with_error(self):
        """测试错误结果转换。"""
        result = ToolCallResult(tool_name="test", result=None, success=False, error="fail")
        d = result.to_dict()
        assert d["success"] is False
        assert d["error"] == "fail"


class TestTurnContext:
    """TurnContext 测试类。"""
    
    def test_initial_state(self):
        """测试初始状态。"""
        ctx = TurnContext(user_message="hello")
        assert ctx.user_message == "hello"
        assert ctx.messages == []
        assert ctx.tool_calls == []
        assert ctx.tool_results == []
        assert ctx.assistant_response is None
        assert not ctx.is_complete
    
    def test_add_tool_call(self):
        """测试添加工具调用。"""
        ctx = TurnContext()
        ctx.add_tool_call("read_file", {"path": "/test.txt"})
        
        assert len(ctx.tool_calls) == 1
        assert ctx.tool_calls[0]["name"] == "read_file"
        assert ctx.tool_calls[0]["args"]["path"] == "/test.txt"
        assert "id" in ctx.tool_calls[0]
    
    def test_add_tool_result(self):
        """测试添加工具执行结果。"""
        ctx = TurnContext()
        result = ToolCallResult(tool_name="test", result="done")
        ctx.add_tool_result(result)
        
        assert len(ctx.tool_results) == 1
        assert len(ctx.messages) == 1
        assert ctx.messages[0]["role"] == "tool"
    
    def test_has_pending_tools(self):
        """测试待执行工具检测。"""
        ctx = TurnContext()
        assert not ctx.has_pending_tools()
        
        ctx.add_tool_call("test", {})
        assert ctx.has_pending_tools()
        
        ctx.is_complete = True
        assert not ctx.has_pending_tools()
    
    def test_finalize(self):
        """测试最终化。"""
        ctx = TurnContext(user_message="hi", assistant_response="hello")
        ctx.add_tool_call("test", {})
        # 添加工具结果，这样 messages 才会有内容
        ctx.add_tool_result(ToolCallResult(tool_name="test", result="done"))
        
        result = ctx.finalize()
        
        assert ctx.is_complete is True
        assert result["user_message"] == "hi"
        assert result["assistant_response"] == "hello"
        assert result["tool_calls_count"] == 1
        assert result["messages_count"] >= 1
        assert "summary" in result
    
    def test_generate_summary(self):
        """测试摘要生成。"""
        ctx = TurnContext(user_message="test message", assistant_response="response")
        summary = ctx._generate_summary()
        
        assert "test message" in summary
        assert "response" in summary
    
    def test_reset(self):
        """测试重置。"""
        ctx = TurnContext()
        ctx.add_tool_call("test", {})
        ctx.is_complete = True
        
        ctx.reset()
        
        assert ctx.tool_calls == []
        assert ctx.is_complete is False
        assert ctx.metadata == {}
    
    def test_str_representation(self):
        """测试字符串表示。"""
        ctx = TurnContext(messages=[{"role": "user"}], tool_calls=[{"name": "test"}])
        s = str(ctx)
        assert "messages=1" in s
        assert "tools=1" in s
    
    def test_empty_context(self):
        """测试空上下文。"""
        ctx = TurnContext()
        result = ctx.finalize()
        assert result["summary"] == "空对话"
