#!/usr/bin/env python3
"""phase-advance / state-get / state-recover 子命令。"""
import json
import sys

from src.cli.helpers import exit_phase_value_error
from src.utils.error_codes import (
    ERR_PARAM_INVALID,
    ERR_INTERNAL,
    ERR_STATE_NOT_FOUND,
    ERR_STATE_CORRUPTED,
)


def run_phase_advance(args, wf, ctx):
    logger = ctx.logger
    try:
        if args.force and not args.reason:
            logger.error("❌ --force 参数需要 --reason 说明")
            sys.exit(ERR_PARAM_INVALID)

        advance_result = wf.advance_phase(
            new_phase=args.phase,
            session_id=args.session_id,
            force=args.force,
            force_reason=args.reason,
        )

        logger.info(f"✅ 阶段已推进: {advance_result.get('current_phase', args.phase)}")
        print(json.dumps(advance_result, indent=2, ensure_ascii=False))
        sys.exit(0)

    except ValueError as e:
        logger.error(f"❌ {e}")
        exit_phase_value_error(e)
    except Exception as e:
        logger.error(f"❌ 阶段推进失败: {e}")
        sys.exit(ERR_INTERNAL)


def run_state_get(args, wf, ctx):
    logger = ctx.logger
    try:
        state_file_path = wf.state_file
        if state_file_path.exists():
            try:
                with open(state_file_path, "r") as f:
                    json.load(f)
            except json.JSONDecodeError as e:
                logger.error(f"❌ workflow_state.json 损坏: {e}")
                logger.info("💡 提示: 请手动修复文件或重新初始化项目")
                sys.exit(ERR_STATE_CORRUPTED)

        state = wf.get_current_state()

        if args.format == "json":
            output = state
            if not args.include_history and "checkpoints" in state:
                output = state.copy()
                output["checkpoints_summary"] = f"{len(state['checkpoints'])} 个检查点"
                del output["checkpoints"]
            print(json.dumps(output, indent=2, ensure_ascii=False))
        else:
            print(f"📋 项目状态: {wf.project_id}")
            print(f"   当前阶段: {state.get('current_phase', 'N/A')}")
            print(f"   当前 Session ID: {state.get('current_session_id', 'N/A')}")
            print(f"   检查点数量: {len(state.get('checkpoints', []))}")

        sys.exit(0)

    except FileNotFoundError:
        logger.error("❌ workflow_state.json 不存在，请先初始化项目")
        sys.exit(ERR_STATE_NOT_FOUND)
    except Exception as e:
        logger.error(f"❌ 获取状态失败: {e}")
        sys.exit(ERR_INTERNAL)


def run_state_recover(args, wf, ctx):
    logger = ctx.logger
    try:
        recovery_plan = wf.recover_state()

        if args.checkpoint_id:
            logger.info(f"🔄 从检查点 {args.checkpoint_id} 恢复...")
            logger.info("ℹ️  状态恢复功能需要进一步实现")
            logger.info("💡 建议: 使用 workflow_state.json 中的最新检查点信息手动恢复")
        else:
            print("📋 状态恢复建议:")
            print(json.dumps(recovery_plan, indent=2, ensure_ascii=False))

        sys.exit(0)

    except FileNotFoundError:
        logger.error("❌ workflow_state.json 不存在")
        sys.exit(ERR_STATE_NOT_FOUND)
    except Exception as e:
        logger.error(f"❌ 状态恢复失败: {e}")
        sys.exit(ERR_INTERNAL)
