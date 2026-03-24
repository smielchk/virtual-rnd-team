# 可靠性机制 — 完整时序图

## 一句话总结

**将"PM自觉审核"变为"CLI代码级硬约束"，防止不完整产出流入下游环节。**

## 流程入口

PM（天清）日常执行SOP时的3个CLI命令：

| 命令 | 作用 | 触发时机 |
|------|------|---------|
| `openclaw pm status --repo xxx` | 查看子任务健康度 | 定期检查或主动查看 |
| `openclaw pm review --artifact xxx --type xxx` | 手动审核某个文件 | 审核产出物时 |
| `openclaw pm approve --repo xxx --phase xxx` | **核心门禁**，推进阶段 | 每个阶段完成后执行 |

## 时序图

```mermaid
sequenceDiagram
    participant 爸爸 as 爸爸(人类专家)
    participant PM as 天清(PM)
    participant CLI as CLI门禁
    participant SM as SessionMonitor
    participant OP as OutputProbe
    participant RE as ReviewEngine
    participant BA as BA(分析师)
    participant SA as SA(架构师)
    participant Dev as Dev(开发者)
    participant RD as RetryDispatcher

    爸爸->>PM: 给一个需求

    rect rgb(240, 248, 255)
        Note over PM,BA: 阶段1: 需求分析
        PM->>SM: register_session(BA, requirement)
        SM-->>SM: 写入session_registry.json
        PM->>BA: sessions_spawn(需求任务)
        
        alt 子任务正常完成
            BA-->>PM: 返回PRD文件
            SM->>SM: mark_completed(session)
        else 子任务超时/卡死
            SM->>SM: detect_stuck_sessions()
            SM-->>PM: 发现STUCK任务
            PM->>RD: classify_failure(输出)
            RD-->>PM: failureType=TIMEOUT
            PM->>RD: should_retry(session)
            alt 可重试
                RD-->>PM: should_retry=True, 增强指令
                PM->>BA: sessions_spawn(增强任务)
            else 已达最大重试
                RD->>RD: build_human_notification()
                RD-->>PM: 人工介入通知
                PM->>爸爸: 飞书通知: 需要人工介入
            end
        end
    end

    rect rgb(255, 248, 240)
        Note over PM,CLI: 阶段1: 审核门禁(Approve)
        PM->>CLI: pm approve --phase requirement
        
        CLI->>OP: probe_prd(PRD文件)
        OP-->>CLI: (完整, issues)
        
        alt probe发现问题
            OP-->>CLI: issues=[截断/缺章节...]
            CLI-->>PM: ❌ exit 1 拒绝
        else probe通过
            CLI->>RE: run_review(PRD, requirements)
            RE->>RE: 检查PRD-01~06
            alt 有阻断项失败
                RE-->>CLI: REWORK/ESCALATE
                CLI-->>PM: ❌ exit 1 拒绝
                Note over PM: 要求BA返工
            else 全部通过
                RE-->>CLI: APPROVE, score=0.9
                CLI->>CLI: 执行原approve逻辑
                CLI-->>PM: ✅ exit 0 通过
                CLI->>CLI: advance_phase(requirement→design)
            end
        end
    end

    rect rgb(240, 255, 240)
        Note over PM,SA: 阶段2: 设计
        PM->>SA: sessions_spawn(设计任务)
        SA-->>PM: 返回设计文档+design_manifest
        PM->>CLI: pm approve --phase design
        CLI->>OP: probe_design(设计文档)
        CLI->>RE: run_review(设计, design)
        RE->>RE: 检查DES-01~06 + manifest存在性
        alt 通过
            CLI-->>PM: ✅ 设计审核通过
            CLI->>CLI: advance_phase(design→dev)
        else 不通过
            CLI-->>PM: ❌ 拒绝, 要求SA返工
        end
    end

    rect rgb(255, 240, 248)
        Note over PM,Dev: 阶段3: 开发
        PM->>Dev: sessions_spawn(开发任务)
        Dev-->>PM: 返回源码+traceability_manifest
        PM->>CLI: pm approve --phase dev
        CLI->>OP: probe_code(源码目录)
        CLI->>RE: run_review(源码, src)
        RE->>RE: 检查SRC-01~05(含敏感信息/manifest)
        alt 通过
            CLI-->>PM: ✅ 开发审核通过
            CLI->>CLI: advance_phase(dev→test)
        else 不通过
            CLI-->>PM: ❌ 拒绝(如: 发现硬编码密钥)
        end
    end

    PM->>爸爸: 🎉 全部阶段完成, 可以部署
```

## 6个模块职责

| 模块 | 职责 | 自动/手动 |
|------|------|----------|
| SessionMonitor | 子任务注册、轮询更新、STUCK检测、状态持久化 | 自动 |
| OutputProbe | 文件完整性检测（截断、代码块闭合、结构检查） | 自动（approve时调用） |
| ReviewEngine | 结构化审核（5种产出物类型，阻断/非阻断分层） | 自动（approve时调用） |
| CLI门禁 | approve内嵌审核，不合格exit 1 | 手动调用（PM执行） |
| RetryDispatcher | 失败分类、重试决策、增强指令构建、人工通知 | 手动调用（PM判断后） |
| 全局集成 | workflow_state扩展、阶段推进、状态恢复 | 自动 |

## 关键约束

- **零外部依赖**：纯Python标准库
- **审核不可绕过**：approve命令内嵌审核，exit 1无法跳过
- **阻断项 vs 非阻断项**：致命问题拦截，非致命问题仅警告
- **重试最多1次**：第2次失败自动通知人工介入
- **STUCK按角色差异化**：BA 10min / SA 20min / Dev 40min
