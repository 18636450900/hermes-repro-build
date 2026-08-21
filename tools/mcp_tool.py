"""MCP (Model Context Protocol) Tool for Hermes Agent.

Provides MCP server connection and tool calling functionality.
Simplified version of production tools/mcp_tool.py.

生产版参考: tools/mcp_tool.py
简化版职责: MCP 协议基础客户端
"""

import json
import logging
import os
import subprocess
import asyncio
from typing import Dict, List, Optional, Any
from pathlib import Path

logger = logging.getLogger(__name__)

# MCP 标准输入输出协议
MCP_STDIO = "stdio"
MCP_HTTP = "http"


class MCPClient:
    """MCP 客户端（简化版）"""

    def __init__(self, server_name: str, command: str, args: List[str] = None,
                 env: Dict[str, str] = None):
        self.server_name = server_name
        self.command = command
        self.args = args or []
        self.env = env or {}
        self.process = None
        self.request_id = 0

    async def initialize(self) -> Dict:
    async def initialize(self):
        """初始化 MCP 连接。

        【MCP 协议握手流程】：
        1. 客户端启动子进程（npx 命令）
        2. 发送 initialize 请求（声明协议版本、客户端信息）
        3. 服务端返回 capabilities（支持哪些功能）
        4. 握手成功后可调用 tools/list 和 tools/call

        【为什么用子进程】——MCP 服务器是独立进程：
        - MCP 协议设计为进程间通信（stdio）
        - 每个 MCP 服务器是一个独立程序（如 filesystem server）
        - 客户端通过 stdin/stdout 发送 JSON-RPC 消息

        【request_id 的作用】——JSON-RPC 2.0 要求：
        - 每个请求有唯一 ID，响应时用 id 匹配
        - 自增计数器保证 ID 不重复
        - 多线程环境下需注意并发问题（本简化版串行处理）
        """
        full_args = [self.command] + self.args
        self.process = subprocess.Popen(
            full_args,
            stdin=subprocess.PIPE,
            output=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={**os.environ, **self.env}
        )

        """初始化 MCP 连接"""
        # 启动子进程
        full_args = [self.command] + self.args
        self.process = subprocess.Popen(
            full_args,
            stdin=subprocess.PIPE,
            output=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={**os.environ, **self.env}
        )

        # 发送 initialize 请求
        request = {
            "jsonrpc": "2.0",
            "id": self.request_id,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {
                    "name": "hermes-mcp-client",
                    "version": "1.0.0"
                }
            }
        }
        self.request_id += 1

        # 发送请求
        self.process.stdin.write(json.dumps(request).encode() + b'\n')
        self.process.stdin.flush()

        # 读取响应
        response = await self._read_response()
        return response

    async def list_tools(self) -> List[Dict]:
        """列出服务器提供的工具"""
        request = {
            "jsonrpc": "2.0",
            "id": self.request_id,
            "method": "tools/list",
            "params": {}
        }
        self.request_id += 1

        self.process.stdin.write(json.dumps(request).encode() + b'\n')
        self.process.stdin.flush()

        response = await self._read_response()
        return response.get("result", {}).get("tools", [])

    async def call_tool(self, name: str, arguments: Dict = None) -> Dict:
        """调用工具"""
        request = {
            "jsonrpc": "2.0",
            "id": self.request_id,
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments or {}
            }
        }
        self.request_id += 1

        self.process.stdin.write(json.dumps(request).encode() + b'\n')
        self.process.stdin.flush()

        response = await self._read_response()
        return response.get("result", {})

    async def _read_response(self) -> Dict:
        """读取响应"""
        if self.process and self.process.stdout:
            line = await asyncio.get_event_loop().run_in_executor(
                None, self.process.stdout.readline
            )
            if line:
                try:
                    return json.loads(line.decode())
                except json.JSONDecodeError:
                    return {"error": f"Invalid JSON: {line}"}
        return {}

    def close(self):
        """关闭连接"""
        if self.process:
            self.process.terminate()
            self.process.wait()


# MCP 服务器注册表
_MCP_SERVERS = {
    "filesystem": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"],
        "description": "文件系统 MCP 服务器"
    },
    "memory": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-memory"],
        "description": "内存 MCP 服务器"
    },
}


def mcp_list_servers() -> str:
    """列出可用的 MCP 服务器"""
    servers = []
    for name, config in _MCP_SERVERS.items():
        servers.append({
            "name": name,
            "command": config["command"],
            "args": config["args"],
            "description": config["description"]
        })
    return json.dumps(servers, ensure_ascii=False, indent=2)


def mcp_connect_server(server_name: str) -> str:
    """连接到 MCP 服务器

    Args:
        server_name: 服务器名称
    """
    if server_name not in _MCP_SERVERS:
        return json.dumps({
            "error": f"Unknown server: {server_name}. Available: {list(_MCP_SERVERS.keys())}"
        }, ensure_ascii=False)

    config = _MCP_SERVERS[server_name]
    client = MCPClient(server_name, config["command"], config["args"])

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(client.initialize())
        loop.close()
        return json.dumps({
            "connected": True,
            "server": server_name,
            "result": result
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": str(e)
        }, ensure_ascii=False)


def mcp_list_tools(server_name: str) -> str:
    """列出 MCP 服务器的工具"""
    if server_name not in _MCP_SERVERS:
        return json.dumps({
            "error": f"Unknown server: {server_name}"
        }, ensure_ascii=False)

    config = _MCP_SERVERS[server_name]
    client = MCPClient(server_name, config["command"], config["args"])

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(client.initialize())
        tools = loop.run_until_complete(client.list_tools())
        loop.close()
        return json.dumps({
            "server": server_name,
            "tools": tools
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": str(e)
        }, ensure_ascii=False)


def mcp_call_tool(server_name: str, tool_name: str, arguments: str = "{}") -> str:
    """调用 MCP 服务器的工具

    Args:
        server_name: 服务器名称
        tool_name: 工具名称
        arguments: JSON 格式的参数字符串
    """
    if server_name not in _MCP_SERVERS:
        return json.dumps({
            "error": f"Unknown server: {server_name}"
        }, ensure_ascii=False)

    try:
        args = json.loads(arguments) if arguments else {}
    except json.JSONDecodeError:
        return json.dumps({
            "error": f"Invalid JSON arguments: {arguments}"
        }, ensure_ascii=False)

    config = _MCP_SERVERS[server_name]
    client = MCPClient(server_name, config["command"], config["args"])

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(client.initialize())
        result = loop.run_until_complete(client.call_tool(tool_name, args))
        loop.close()
        return json.dumps({
            "server": server_name,
            "tool": tool_name,
            "result": result
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "error": str(e)
        }, ensure_ascii=False)
