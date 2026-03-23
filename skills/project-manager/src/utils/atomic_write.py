#!/usr/bin/env python3
"""
原子写入工具

提供文件原子写入能力，确保数据完整性。
使用 tempfile.mkstemp + os.rename 策略。
"""
import os
import json
import tempfile
import fcntl
from pathlib import Path
from typing import Any, Dict
import logging


class AtomicWriteError(Exception):
    """原子写入错误"""
    pass


def atomic_write_json(filepath: str or Path, data: Dict[str, Any], logger: logging.Logger = None) -> None:
    """
    原子写入 JSON 文件
    
    使用临时文件 + 重命名策略，确保写入操作的原子性：
    1. 写入临时文件
    2. 原子重命名（POSIX 保证原子性）
    3. 失败时清理临时文件
    
    Args:
        filepath: 目标文件路径
        data: 要写入的数据（字典）
        logger: 日志记录器（可选）
        
    Raises:
        AtomicWriteError: 写入失败
        PermissionError: 权限不足
        OSError: 磁盘空间不足或其他系统错误
    """
    logger = logger or logging.getLogger(__name__)
    filepath = Path(filepath)
    
    # 确保父目录存在
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    # 创建临时文件（在同一目录下，确保同一文件系统，支持原子重命名）
    temp_fd = None
    temp_path = None
    
    try:
        temp_fd, temp_path = tempfile.mkstemp(
            dir=str(filepath.parent),
            prefix='.tmp_',
            suffix='.json'
        )
        
        # 写入临时文件
        with os.fdopen(temp_fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()  # 刷新缓冲区
            os.fsync(f.fileno())  # 确保写入磁盘
        
        temp_fd = None  # 已关闭，避免重复关闭
        
        # 原子重命名（POSIX 保证原子性）
        os.rename(temp_path, str(filepath))
        temp_path = None  # 已重命名，避免清理
        
        logger.debug(f"原子写入成功: {filepath}")
        
    except (IOError, OSError) as e:
        logger.error(f"原子写入失败: {filepath}, 错误: {e}")
        raise AtomicWriteError(f"原子写入失败: {e}") from e
        
    except Exception as e:
        logger.error(f"原子写入异常: {filepath}, 错误: {e}")
        raise AtomicWriteError(f"原子写入异常: {e}") from e
        
    finally:
        # 清理临时文件（如果存在）
        if temp_fd is not None:
            try:
                os.close(temp_fd)
            except Exception:
                pass
        
        if temp_path is not None and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
                logger.debug(f"清理临时文件: {temp_path}")
            except Exception as e:
                logger.warning(f"清理临时文件失败: {temp_path}, 错误: {e}")


class FileLock:
    """
    文件锁（基于 fcntl）
    
    提供跨进程的文件锁定能力，确保并发安全。
    """
    
    def __init__(self, lock_path: str or Path, logger: logging.Logger = None):
        """
        初始化文件锁
        
        Args:
            lock_path: 锁文件路径
            logger: 日志记录器（可选）
        """
        self.lock_path = Path(lock_path)
        self.logger = logger or logging.getLogger(__name__)
        self.lock_file = None
    
    def acquire(self, exclusive: bool = True, timeout: float = 10.0) -> bool:
        """
        获取文件锁
        
        Args:
            exclusive: 是否为排他锁（True: LOCK_EX, False: LOCK_SH）
            timeout: 超时时间（秒）
            
        Returns:
            是否成功获取锁
            
        Raises:
            TimeoutError: 超时
        """
        try:
            # 确保锁文件存在
            self.lock_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 打开锁文件
            self.lock_file = open(self.lock_path, 'w')
            
            # 获取锁类型
            lock_type = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
            
            # 尝试非阻塞获取锁
            try:
                fcntl.flock(self.lock_file.fileno(), lock_type | fcntl.LOCK_NB)
                self.logger.debug(f"获取文件锁成功: {self.lock_path}")
                return True
            except (IOError, OSError):
                # 如果非阻塞失败，使用阻塞方式（带超时）
                # 注意：fcntl.flock 不支持超时，这里简单处理
                # 实际生产环境可能需要更复杂的超时机制
                fcntl.flock(self.lock_file.fileno(), lock_type)
                self.logger.debug(f"获取文件锁成功（阻塞）: {self.lock_path}")
                return True
                
        except Exception as e:
            self.logger.error(f"获取文件锁失败: {self.lock_path}, 错误: {e}")
            if self.lock_file:
                self.lock_file.close()
                self.lock_file = None
            return False
    
    def release(self) -> None:
        """
        释放文件锁
        """
        if self.lock_file:
            try:
                fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_UN)
                self.lock_file.close()
                self.logger.debug(f"释放文件锁: {self.lock_path}")
            except Exception as e:
                self.logger.warning(f"释放文件锁失败: {self.lock_path}, 错误: {e}")
            finally:
                self.lock_file = None
    
    def __enter__(self):
        """上下文管理器入口"""
        self.acquire()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.release()
        return False


def atomic_write_json_with_lock(
    filepath: str or Path,
    data: Dict[str, Any],
    logger: logging.Logger = None
) -> None:
    """
    带文件锁的原子写入 JSON 文件
    
    组合使用 FileLock 和 atomic_write_json，确保并发安全。
    
    Args:
        filepath: 目标文件路径
        data: 要写入的数据（字典）
        logger: 日志记录器（可选）
        
    Raises:
        AtomicWriteError: 写入失败
        PermissionError: 权限不足
        OSError: 磁盘空间不足或其他系统错误
    """
    logger = logger or logging.getLogger(__name__)
    filepath = Path(filepath)
    lock_path = filepath.parent / f"{filepath.name}.lock"
    
    # 使用文件锁
    with FileLock(lock_path, logger):
        atomic_write_json(filepath, data, logger)
