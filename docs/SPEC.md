# 余线柜接入协议

线卷长度和所有端点用严格整数毫米。从每卷独立的零点测起，采用 `[起点, 终点)`。尺报的机台、代次和检查点修订可在值班台查询。`inspection` 统计上报原始长度，有重叠的报告会各算一次。`adjudication` 按卷和检查点显示最新修订以及未一致的读数。人工签发的可裁图由 `map` 保存，规格为互不重叠的经确认区间。

| 表单 | 字段 | 动作 |
|---|---|---|
| `spool` | `spool batch length fibre station` | 登记一卷余线 |
| `reel-basket` | `batch station reels` | 整篮登记余卷 |
| `reading` | `ticket batch bench generation rows` | 记录机台尺报，每行有 `spool point revision span` |
| `map` | `spool mark cleared registrar` | 保存人工确认图 |
| `order` | `order work fibre nominal minimum due bench` | 登记一项裁线需求 |
| `orders` | `promises` | 成组合批登记裁线需求 |
| `reserve` | `plan batch cutter at cuts` | 预占裁单，每件有 `strand order spool span map` |
| `cut` | `plan cutter at` | 确认执行裁切 |
| `cancel` | `plan cutter at note` | 取消尚未裁切的裁单 |
| `check-in` | `check plan receiver at pieces` | 整张裁单签收，每件有 `strand mm` |
| `pickup` | `pull strand order bench at minimum` | 实际领取对应工单的线段 |
| `count` | `entry spool at checker observed` | 登记库存盘点，每件有 `strand mm` |

`free` 显示每卷尚未预占的连续段，`options` 查某工单的连续候选。`print` 返回裁单和贴纸内容。`receipt` 回读签收凭单，`shelf` 按实际长度和时刻读库存，`material-flow` 查整卷保管收支。用 `shift` 或 `pickup-log` 查询班次。文中的时刻用当周分钟数。HTTP 写入返回 JSON，成功 200，格式或业务校验失败 400，引用不存在 404，账本异常 503。
