# 本地台账操作

需要 Python 3.9+，只用标准库，无网络调用。Codex 负责把自然描述整理为 JSON 再执行，不要求业务员手填。下列 `SKILL_DIR` 指实际安装目录；`DATA_DIR` 指固定的业务数据目录，路径包含空格时正确引用。运行时用 Python 的 sys.executable 或已核实的 python3/python，不假设每台电脑命令名相同。

建议数据路径：`CODEX_HOME/sales-champion-007-data`；未设置 CODEX_HOME 时为用户主目录 `.codex/sales-champion-007-data`。此路径不同于 skill 目录，更新/重装不会删除业务数据。多人共用设备请使用独立操作系统账号；文件夹和自报姓名不提供真正访问控制。

首次绑定（业务员/团队先由当前用户确认）：

```sh
python3 "$SKILL_DIR/scripts/ledger.py" --data-dir "$DATA_DIR" init --employee '员工稳定编号或姓名' --team '所属团队'
python3 "$SKILL_DIR/scripts/ledger.py" --data-dir "$DATA_DIR" gate
```

初始化后编辑数据目录的 config.json：`weekdays` 为周一=0至周日=6，`holidays` 是不工作日期，`extra_workdays` 是额外工作日期（优先于休息日），日期格式 YYYY-MM-DD；`calendar_confirmed` 在确认公司实际日历后设为 true。默认 Asia/Shanghai。改日历不会自动改已有任务到期日，涉及已有记录需核对并保留变更依据，不可通过改日历规避反馈。

每次客户分析用 analyze 的输入 JSON：

```json
{
  "client_id": "客户稳定编号",
  "client_name": "客户名称或临时客户名",
  "basis": "资料出处、客户原话、事实与待核实项",
  "summary": "客户画像、需求和当前障碍",
  "strategy": "成交切入点与跟进策略及原因",
  "script": "当前建议话术",
  "next_action": "下一步动作及负责人",
  "next_time": "约定时间或明确触发条件"
}
```

```sh
python3 "$SKILL_DIR/scripts/ledger.py" --data-dir "$DATA_DIR" analyze --input '/实际路径/analysis.json'
```

同一客户同一天合并为一个任务；每次 analyze 更新建议并将当天反馈改为未完成，历史审计事件保留。隔天新任务单独记。人工核对同名客户再复用编号，不把不同公司混合。禁止为规避 gate 分配新身份/新目录。

补反馈 JSON（未知、没有回复或尚未执行均如实写，不补造）：

```json
{
  "actual_action": "实际动作；未执行时写原因",
  "customer_reply": "客户原话，或尚未回复/尚未联系",
  "status": "F",
  "next_action": "下一步动作及负责人",
  "next_time": "具体时间或明确触发条件"
}
```

A 已成交、B 谈判中、C 已报价、D 已测试、E 持续跟进、F 待回复、G 暂无需求、H 已流失、I 尚未执行。A/H 另外提供 `result_basis` 记录成交/流失依据；这仍是用户提供的记录，脚本不验证订单真伪。

```sh
python3 "$SKILL_DIR/scripts/ledger.py" --data-dir "$DATA_DIR" feedback --client-id '客户编号' --day '分析日期YYYY-MM-DD' --input '/实际路径/feedback.json'
python3 "$SKILL_DIR/scripts/ledger.py" --data-dir "$DATA_DIR" gate
python3 "$SKILL_DIR/scripts/ledger.py" --data-dir "$DATA_DIR" report
python3 "$SKILL_DIR/scripts/ledger.py" --data-dir "$DATA_DIR" history --client-id '客户编号'
```

report 可加 `--day YYYY-MM-DD`。无客户日 feedback_rate 为 null，展示为“不适用”。报告是所选日期客户分析任务截至查询时的反馈；A 状态数量不能直接当作当天新订单数。历史逾期任务在 overdue 单列。

gate 的 blocked=true 是有到期未反馈记录；analyze 会再检查且拒绝保存（退出码2），反馈后重查。错误退出码1，不得将错误当作检查通过。SQLite 事务保证同本地数据库串行写入；不建议把 SQLite 文件放在多电脑网络盘充当共享 CRM。

备份数据目录要在停止写入时复制 config.json 与 ledger.sqlite3。安装包不能夹带该目录，也不能把客户输入 JSON 留在可分发的 skill 中。台账仅本地持久化与流程约束，可被文件拥有者修改，不具备企业身份认证、防篡改或跨电脑强制管理。
