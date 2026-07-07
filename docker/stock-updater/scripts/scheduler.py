"""
Stock Data Updater — 主调度器
- 首次启动: 自动全量下载 (1999-至今)
- 每个交易日 15:30: 增量更新当日数据
"""
import os
import sys
import time
import logging
from datetime import datetime
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

sys.path.insert(0, str(Path(__file__).parent))

from download_full import download_full
from update_daily import update_daily

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)
# 强制刷新日志，确保在 Docker logs 中实时可见
for handler in logging.root.handlers:
    handler.setStream(sys.stdout)
    handler.flush = lambda: handler.stream.flush()
logger = logging.getLogger(__name__)

DATA_DIR = Path('/data')
FULL_DOWNLOAD_FLAG = DATA_DIR / '.full_download_done'
REFERENCE_DIR = DATA_DIR / 'reference'
DAILY_DIR = DATA_DIR / 'daily'


def check_and_full_download():
    """如果未完成全量下载，执行首次全量下载"""
    if FULL_DOWNLOAD_FLAG.exists():
        logger.info("全量下载标记已存在，跳过")
        return

    logger.info("=" * 60)
    logger.info("首次启动：开始全量下载 (1999-至今)")
    logger.info("预计耗时 30-60 分钟，请耐心等待...")
    logger.info("=" * 60)

    try:
        download_full(DATA_DIR)
        FULL_DOWNLOAD_FLAG.touch()
        logger.info("全量下载完成！")
    except Exception as e:
        logger.error(f"全量下载失败: {e}")
        logger.info("将在下次启动时重试")


def scheduled_update():
    """定时增量更新"""
    logger.info("=" * 40)
    logger.info(f"定时增量更新开始: {datetime.now()}")
    try:
        today = datetime.now().strftime('%Y-%m-%d')
        update_daily(DATA_DIR, today)
        logger.info("增量更新完成")
    except Exception as e:
        logger.error(f"增量更新失败: {e}")


if __name__ == '__main__':
    logger.info("Stock Data Updater 启动")

    # 确保目录存在
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
    DAILY_DIR.mkdir(parents=True, exist_ok=True)

    # 先执行全量检查
    check_and_full_download()

    # 启动定时任务：周一至周五 15:30 (A股收盘后)
    scheduler = BlockingScheduler(timezone='Asia/Shanghai')
    scheduler.add_job(
        scheduled_update,
        CronTrigger(day_of_week='mon-fri', hour=15, minute=30),
        id='daily_update',
        name='每日K线增量更新',
        misfire_grace_time=3600
    )

    logger.info("定时任务已注册: 周一至周五 15:30")
    logger.info("等待定时触发... (按 Ctrl+C 停止)")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("调度器已停止")
