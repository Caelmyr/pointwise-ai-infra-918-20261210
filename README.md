# 手工装订余线柜

## 本机运行

使用 Python 3.11，在本目录直接运行。

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m threadstock demo
PYTHONPATH=src python3 -m threadstock bench --amount 125 --width 17
PYTHONPATH=src python3 -m threadstock fuzz --amount 125 --loops 37 --seed 1339
```

`demo` 完成一件短线的入柜、切段、签收和重开查询。`bench` 查看机台尺报整理耗时，`fuzz` 以固定种子切分和重排同一份记录，核对原始报告长度的归约。

```sh
export PYTHONPATH=src
python3 -m threadstock --file var/thread.sqlite apply spool examples/reel.json
python3 -m threadstock --file var/thread.sqlite apply reading examples/desk-west.json
python3 -m threadstock --file var/thread.sqlite apply reading examples/desk-east.json
python3 -m threadstock --file var/thread.sqlite apply orders examples/orders.json
python3 -m threadstock --file var/thread.sqlite view inspection batch=R100 generation=7
python3 -m threadstock --file var/thread.sqlite apply derive-map examples/derive-a.json
python3 -m threadstock --file var/thread.sqlite apply layout examples/layout-r100.json
python3 -m threadstock --file var/thread.sqlite apply cut examples/cut-r100.json
python3 -m threadstock --file var/thread.sqlite apply check-in examples/checkin-r100.json
python3 -m threadstock --file var/thread.sqlite view receipt check=ReturnA
python3 -m threadstock --file var/thread.sqlite serve --port 19384
```

`derive-map` 用同批有效尺报直接推出该卷可裁图，`layout` 按默认交件做法（长件优先）从有效尺报出一张可执行裁单，无需手抄可裁图和区间。修边签收示例见 `examples/checkin-r100-trim.json`：实收不短于工单下限即可入库，差值按废线单记。

HTTP 以 `POST /write/<表单>` 写入，用 `GET /read/<视图>?字段=值` 查询。`GET /healthz` 返回柜台运行状态。表单、库存字段和坐标格式见 [工坊接入协议](docs/SPEC.md)，数据流见 [工程设计](docs/DESIGN.md)。

## 可选容器

```sh
docker compose up --build
```

端口 19384 映射容器 8080，SQLite 账本使用命名卷。
