# CONTEXT_FOR_NEXT_AGENT — sat-mock

最后更新: 2026-09-27

## 项目当前状态

 éner可用的本地 Bluebook 风格 SAT 模考系统（Vue3 + Vite SPA），6 套真题 pack 共 286 题、答案覆盖率 100%。Git 主干已推送 GitHub（见远程资源）。

## 数据流架构

```
原始素材（~/高二/…，不在本仓）
  → tools/ 转换器（LaTeX 双卷 > 文本层 PDF > OCR 兜底，qwen 视觉）
    → data/packs/<packId>/pack.json（docs/SCHEMA.md 契约）
      → app/sync-packs.sh 同步至 app/public/packs/（生成 index.json）
        → Vue3 SPA：Home(选题) → Test(答题/计时/模块锁) → Report(评分/错题导出)
```

## 最后一次完成的工作

- 2026-09-27：缺陷狩猎修复轮（momus 角色 agent）：P0×4/P1×7/P2×8 — SPR 多答案评分、分数估算量纲、收卷竞态守卫、存档恢复校验、KaTeX 货币误判、tools CLI 校验（commit 7467555）
- 2026-09-27：文档精修 + GitHub 建库推送
- 2026-09-27：AI 解答补全答案键（三模型多数票，40 题 3/3 全一致 / 7 题 2/3 / 0 分裂；provenance 含低置信标记 6 处）
- 2026-09-26：三套 2023-06 RW LaTeX 双卷入 pack（162 题）；转换通道优先级固化
- 2026-09-26：系统 v0.1 交付（app + 2 数学 pack + 转换工具链）

## 遗留问题 / 待办

- [ ] 低置信 AI 答案人工核对：`rw-2023-05:RWM2Q4`、`rw-2023-06-set2:RWM1Q23`（均为 2/3 多数）
- [ ] rw-2023-06-set2 的 M1 Q20-26 + Q10 等 9 题官方答案键（现为 AI 共识，到手覆盖）
- [ ] 分数估算为粗略线性映射，非官方等值表（报告页已披露）
- [ ] 用户将另行提供更多真题下载方案（LaTeX 优先，扫描走 qwen OCR 兜底）

## 远程资源

- GitHub: `xieguaiwu/sat-mock`（私有，master，已推送 fc6e707+文档轮）——API+hex 双证账户拼写（gh hosts.yml 显示不可信）
- 无服务器依赖；OCR 转写用 qwen 百炼通道（本机直连可达）

## 工程包袱（下一位必读）

- `split_env()` 解析 LaTeX 环境时忽略外层悬挂 `\end`；`clean_latex()` 剥壳必须括号配平——否则死循环
- 数据协议有两套：0818hw（0818hw 协议）与 0816hw（内联选项/GRID-IN/FIGURE_Qn），解析器分立勿混用
- Math pack B 的图无图片文件只有 `FIGURE_Qn` 文字描述（figureNote 字段）
- 通道决策：OCR 视觉固定 qwen（LongCat-2.0 无视觉，两度实测）；LongCat 仅文本任务

## 知识图谱

- graphify-out/: 已建立（本次）
- 最后更新: 2026-09-27
