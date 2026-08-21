"""Browser Automation Tool for Hermes Agent.

Provides browser automation using playwright.
Simplified version of production tools/browser_tool.py.

生产版参考: tools/browser_tool.py (5474行)
简化版职责: 基础浏览器操作（导航、截图、点击、输入）
"""

import json
import logging
import os
from typing import Dict, List, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class BrowserTool:
    """浏览器自动化工具（简化版）

    使用 Playwright 进行浏览器自动化操作。
    支持导航、截图、点击、表单填写等基础操作。
    """

    def __init__(self, headless: bool = True):
        self.headless = headless
        self.browser = None
        self.page = None
        self.task_sessions: Dict[str, Dict] = {}

    async def _ensure_browser(self):
    async def _ensure_browser(self):
        """确保浏览器已启动。

        【懒启动】——为什么不直接在 __init__ 启动浏览器：
        - 浏览器启动耗时（~2秒），很多场景用不到
        - 占用内存（Chromium ~300MB），不用时应释放
        - 首次操作时才启动，节省资源（生产版同样懒加载）

        【headless 模式】——为什么默认无头：
        - 服务器/CI 环境没有显示器，必须有 headless
        - 桌面环境可选 False 开启 GUI 模式（调试用）
        - headless 模式下浏览器更快、更稳定

        【为什么静默处理 ImportError】——降级而非崩溃：
        - playwright 是可选依赖，用户可能没装
        - 返回 JSON 错误信息比抛异常更友好
        - 引擎收到错误消息后可告知用户安装 playwright
        """
        if self.browser is None:
            try:
                from playwright.async_api import async_playwright
                pw = await async_playwright().start()
                self.browser = await pw.chromium.launch(headless=self.headless)
                self.page = await self.browser.new_page()
            except ImportError:
                self._playwright_error = "playwright is required. Install with: pip install playwright"
                return False
        return True

        """确保浏览器已启动"""
        if self.browser is None:
            try:
                from playwright.async_api import async_playwright
                pw = await async_playwright().start()
                self.browser = await pw.chromium.launch(headless=self.headless)
                self.page = await self.browser.new_page()
            except ImportError:
                # 静默处理，返回错误信息而非抛出异常
                self._playwright_error = "playwright is required. Install with: pip install playwright"
                return False
        return True

    async def navigate(self, url: str, task_id: str = None) -> str:
        """导航到指定 URL

        Args:
            url: 目标网址
            task_id: 任务 ID（用于多会话管理）

        Returns:
            导航结果，包含页面标题和 URL
        """
        if not await self._ensure_browser():
            return json.dumps({
                "error": getattr(self, '_playwright_error', 'Browser not available'),
                "url": url
            }, ensure_ascii=False)

        try:
            response = await self.page.goto(url, wait_until="domcontentloaded")
            title = await self.page.title()

            result = {
                "url": url,
                "final_url": self.page.url,
                "title": title,
                "status": response.status if response else None,
            }

            # 记录会话
            if task_id:
                self.task_sessions[task_id] = {
                    "url": url,
                    "title": title,
                    "timestamp": __import__('time').time()
                }

            return json.dumps(result, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"Navigation failed: {e}")
            return json.dumps({
                "error": str(e),
                "url": url
            }, ensure_ascii=False)

    async def screenshot(self, task_id: str = None, path: str = None) -> str:
        """截取当前页面截图

        Args:
            task_id: 任务 ID
            path: 保存路径

        Returns:
            截图路径信息
        """
        if not await self._ensure_browser():
            return json.dumps({
                "error": getattr(self, '_playwright_error', 'Browser not available')
            }, ensure_ascii=False)

        try:
            import time
            from pathlib import Path

            save_path = path or f"screenshot_{task_id or 'page'}_{int(time.time())}.png"
            await self.page.screenshot(path=save_path, full_page=True)

            return json.dumps({
                "screenshot_path": save_path,
                "url": self.page.url,
                "title": await self.page.title()
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Screenshot failed: {e}")
            return json.dumps({
                "error": str(e)
            }, ensure_ascii=False)

    async def click(self, selector: str, task_id: str = None) -> str:
        """点击元素

        Args:
            selector: CSS 选择器
            task_id: 任务 ID

        Returns:
            点击结果
        """
        if not await self._ensure_browser():
            return json.dumps({
                "error": getattr(self, '_playwright_error', 'Browser not available'),
                "selector": selector
            }, ensure_ascii=False)

        try:
            element = await self.page.locator(selector)
            await element.click()

            return json.dumps({
                "action": "click",
                "selector": selector,
                "url": self.page.url,
                "success": True
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Click failed: {e}")
            return json.dumps({
                "error": str(e),
                "selector": selector
            }, ensure_ascii=False)

    async def fill(self, selector: str, value: str, task_id: str = None) -> str:
        """填写表单

        Args:
            selector: CSS 选择器
            value: 填写值
            task_id: 任务 ID

        Returns:
            填写结果
        """
        if not await self._ensure_browser():
            return json.dumps({
                "error": getattr(self, '_playwright_error', 'Browser not available'),
                "selector": selector
            }, ensure_ascii=False)

        try:
            element = await self.page.locator(selector)
            await element.fill(value)

            return json.dumps({
                "action": "fill",
                "selector": selector,
                "value": value[:50] + "..." if len(value) > 50 else value,
                "success": True
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Fill failed: {e}")
            return json.dumps({
                "error": str(e),
                "selector": selector
            }, ensure_ascii=False)

    async def get_content(self, selector: str = None, task_id: str = None) -> str:
        """获取页面内容

        Args:
            selector: CSS 选择器（可选，为空则获取全文）
            task_id: 任务 ID

        Returns:
            页面文本内容
        """
        if not await self._ensure_browser():
            return json.dumps({
                "error": getattr(self, '_playwright_error', 'Browser not available')
            }, ensure_ascii=False)

        try:
            if selector:
                content = await self.page.inner_text(selector)
            else:
                content = await self.page.evaluate("document.body.innerText")

            # 截断长内容
            if len(content) > 5000:
                content = content[:5000] + "..."

            return json.dumps({
                "content_length": len(content),
                "content": content,
                "url": self.page.url
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Get content failed: {e}")
            return json.dumps({
                "error": str(e)
            }, ensure_ascii=False)

    async def close(self):
        """关闭浏览器"""
        if self.browser:
            await self.browser.close()
            self.browser = None
            self.page = None


# 工具函数（兼容 sync 调用）
def browser_navigate(url: str, task_id: str = None) -> str:
    """导航到指定 URL（同步包装）"""
    import asyncio
    tool = BrowserTool()
    return asyncio.run(tool.navigate(url, task_id))


def browser_screenshot(task_id: str = None, path: str = None) -> str:
    """截取当前页面截图（同步包装）"""
    import asyncio
    tool = BrowserTool()
    return asyncio.run(tool.screenshot(task_id, path))


def browser_click(selector: str, task_id: str = None) -> str:
    """点击元素（同步包装）"""
    import asyncio
    tool = BrowserTool()
    return asyncio.run(tool.click(selector, task_id))


def browser_fill(selector: str, value: str, task_id: str = None) -> str:
    """填写表单（同步包装）"""
    import asyncio
    tool = BrowserTool()
    return asyncio.run(tool.fill(selector, value, task_id))


def browser_get_content(selector: str = None, task_id: str = None) -> str:
    """获取页面内容（同步包装）"""
    import asyncio
    tool = BrowserTool()
    return asyncio.run(tool.get_content(selector, task_id))
