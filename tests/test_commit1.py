"""Commit 1 验收测试：骨架模块可导入、函数行为正确。"""

import datetime

import hermes_constants
import hermes_logging
import hermes_time
import utils


def test_constants_present():
    assert hermes_constants.APP_NAME == "hermes-agent"
    assert hermes_constants.VERSION


def test_time_iso_and_epoch():
    iso = hermes_time.iso_now()
    # ISO 8601 可被 datetime 解析
    datetime.datetime.fromisoformat(iso)
    assert hermes_time.epoch_seconds() > 0


def test_logging_setup_runs():
    hermes_logging.setup_logging(level=hermes_logging.logging.DEBUG)
    import logging

    assert logging.getLogger().level == logging.DEBUG


def test_utils_slugify():
    assert utils.slugify(" Hello 世界! ") == "Hello-世界"
    assert utils.truncate("x" * 500) == "x" * 197 + "..."