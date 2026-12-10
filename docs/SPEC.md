# 余线柜接入协议

线卷长度和所有端点用严格整数毫米。从每卷独立的零点测起，采用 `[起点, 终点)`。尺报的机台、代次和检查点修订可在值班台查询。`inspection` 统计上报原始长度，有重叠的报告会各算一次。`adjudication` 按卷和检查点显示最新修订以及未一致的读数。人工签发的可裁图由 `map` 保存，规格为互不重叠的经确认区间。`derive-map` 按归还批号和尺报代次取裁决后的有效磨损：同一卷的同一检查点只取最高修订，最高修订完全相同的重报只算一次；若最高修订给出不同区间，该卷拒绝用这批证据出图。有效磨损在每卷上取并集，再对该卷物理边界求补集得到可裁连续段，直接存为新版可裁图；另一卷的短段不可拼来补本卷。机台行分片、乱序或等价重送，推出的区间和长度一致。

| 表单 | 字段 | 动作 |
|---|---|---|
| `spool` | `spool batch length fibre station` | 登记一卷余线 |
| `reel-basket` | `batch station reels` | 整篮登记余卷 |
| `reading` | `ticket batch bench generation rows` | 记录机台尺报，每行有 `spool point revision span` |
| `map` | `spool mark cleared registrar` | 保存人工确认图 |
| `derive-map` | `spool generation registrar` | 用同批有效尺报推出并保存该卷可裁图 |
| `order` | `order work fibre nominal minimum due bench` | 登记一项裁线需求 |
| `orders` | `promises` | 成组合批登记裁线需求 |
| `layout` | `plan batch cutter at` | 按默认交件做法为等待工单排裁并预占裁单 |
| `reserve` | `plan batch cutter at cuts` | 预占裁单，每件有 `strand order spool span map` |
| `cut` | `plan cutter at` | 确认执行裁切 |
| `cancel` | `plan cutter at note` | 取消尚未裁切的裁单 |
| `check-in` | `check plan receiver at pieces` | 整张裁单签收，每件有 `strand mm` |
| `pickup` | `pull strand order bench at minimum` | 实际领取对应工单的线段 |
| `count` | `entry spool at checker observed` | 登记库存盘点，每件有 `strand mm` |

默认交件做法：`layout` 把等待工单按名义长度从长到短排序（同长按交期、单号），逐单在批内同纤维卷上选剩余最多的最紧连续段，从段首量出名义长度。放不下的工单留在等待队列并在返回的 `waiting_for_stock` 里列出，同一段线只能用一次。签收时实量长度不得长于裁单、不得短于工单下限；短出的部分按废线单记在回单上，源卷未裁余额不加回。领取按回单实长判断是否满足所需长度。

`free` 显示每卷尚未预占的连续段，`options` 查某工单的连续候选。`print` 返回裁单和贴纸内容。`receipt` 回读签收凭单，`shelf` 按实际长度和时刻读库存，`material-flow` 查整卷保管收支。用 `shift` 或 `pickup-log` 查询班次。文中的时刻用当周分钟数。HTTP 写入返回 JSON，成功 200，格式或业务校验失败 400，引用不存在 404，账本异常 503。
