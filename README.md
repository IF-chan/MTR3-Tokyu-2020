# MTR3 Tokyu 2020 / 3020 / 6020 Series

东急 2020、3020、6020 系 MTR3 资源包，共 **20 个可选条目**：正常长度 10 款，迷你型 10 款。原始模型、贴图及封面作者：NonPlayerCharacter。

## 安装与选择

将 `[MTR3] Tokyu 2020 Series` 整个目录复制到 Minecraft 的 `resourcepacks` 并启用。目标环境为 Minecraft 1.20.1、MTR Fabric 3.6.7.4、ANTE 1.1.0。脚本使用 `tokyu2020` 命名空间，不依赖东急 5000 系资源包。

- 固定编组：请在 MTR 中**手动选择名称标注的节数**。车位规则控制外观，不会锁定节数选择器。
- 任意编组：三种涂装各有正常和迷你两款。首尾随车厢数定位，中间车全为普通无弓车；单节时使用两端驾驶室、一套车身。资源包不限制节数，实际可用范围由 MTR 决定。
- 原普通和迷你 3020 系 8 节验证车已移除。旧存档需重新选择正式车型。正常长度的 3020 系 8 节正式编组不含 Q-Seat。

车厢代号：H 为驾驶室首车，E 为驾驶室尾车；T 为普通无弓中间车，A、B 为两种位置及朝向的单弓车，D 为双弓车；Q1、Q2 为双弓 Q-Seat 车。代号仅描述外观，不代表车辆动力配置。

## 正常长度（7 款固定＋3 款任意）

长度参数 19，车厢中心间距 20 方块。下表按 1 号车至末车排列，车型从原包对应涂装的单车定义组装。

| 系列／线路 | 车型 | 车序 |
|---|---|---|
| 2020 田园都市线 | 10 节 | H T D T T A T T D E |
| 3020 目黑线 | 6 节 · 增编前 | H T D T D E |
| 3020 目黑线 | 8 节 · 增编后 | H T D T T T D E |
| 6020 大井町线 | 5 节 · 6050 番台各站停车 | H A T D E |
| 6020 大井町线 | 7 节 · 引入 Q-Seat 前 | H T D T T D E |
| 6020 大井町线 | 7 节 · Q-Seat 动态 | H T Q1 T T D E |
| 6020 大井町线 | 7 节 · Q-Seat 固定纵排 | H T Q2 T T D E |

节数、受电弓车位及 Q-Seat 车位参考[日文维基百科「東急2020系電車」各系列编成表](https://ja.wikipedia.org/wiki/東急2020系電車)。两款带 Q-Seat 的 7 节车对应同一实车编组的两种座椅配置。6050 番台使用原包 6020 系涂装，不另行复刻批次细节。

## 迷你型（7 款固定＋3 款任意）

长度参数 9，车厢中心间距 10 方块，使用 `k_train_mini` 转向架。每侧两个双开门口和一个中央窗段，空调居中，受电弓位置为模型 Z=−52 或 +52。迷你型为游戏适配，不对应实车。

| 适用涂装 | 车型 | 车序 |
|---|---|---|
| 2020、3020、6020 | 6 节 | H A T T B E |
| 2020、3020、6020 | 4 节 | H A B E |
| 仅 6020 | 4 节 · Q-Seat 动态 | H Q1 T E |

## 车体、LED 与 Q-Seat

- 三种涂装直接使用原包各自的 PNG。MTR3 原生绘制车身、车门、灯光及固定座椅，使用 SP1900 贯通道、`s_train` 42 段行驶声。开门行程为 11，未修改上下车逻辑。
- ANTE 绘制白色动态 LED，使用 Minecraft 字形，运行编号固定为 `000`，每 4 秒轮换语言，非运营时显示“回送”。
- 动态 Q1：正常 7 节在第 3 节，迷你 4 节在第 2 节。运营时横排座椅随方向切换，非运营时纵排。MTR3 没有 `AT_DEPOT` 条件，以非运营近似在库。未启用 ANTE 时，LED 和 Q1 窗间座椅不会绘制。
- 固定 Q2：正常 7 节的第 3 节始终使用原生纵排座椅。非动态车型不加载动态座椅网格。

## 从仓库根目录重建和验证

[编组目录](scripts/formations.py) 定义车型和车序。[构建脚本](scripts/build_body.py) 使用 Python 3.9+ 标准库，只读原 ZIP，生成注册、模型、贴图、独立车厢属性和脚本数据。保留手写的 `led.js`、`minecraft_font.js`、`qseat.js`。脚本测试另需 JDK 17+ 和本地游戏资源。

```powershell
$source='D:\Game\KivotosRailway_1.20.1\资源包\#日本\Tokyu_2020_3020_6020_Series_V1.0.zip'
$mc='D:\Game\KivotosRailway_1.20.1\.minecraft'
$game="$mc\versions\KR-Minecraft-1.20.1"
python -B scripts/build_body.py $source
python -B tests/validate_pack.py $source -v
java --class-path "$game\mods\MTR-ANTE-1.1.0+1.20.1.jar" tests/LedSmokeTest.java '[MTR3] Tokyu 2020 Series' "$game\KR-Minecraft-1.20.1.jar" "$mc\assets"
```

结构测试覆盖所有固定编组，以及每种任意编组的 1 至 16 节配置。脚本测试使用 ANTE 的 Rhino、DisplayHelper 和 Minecraft 字形，模拟 GPU 与列车状态，不代替游戏内验收。

[普通型移植记录](MTR4-to-MTR3.md)和[迷你型制作记录](Mini%20Train.md)记录的是早期验证车。当前车位、贴图及注册以本页和正式目录为准。

仓库代码许可证不代表第三方模型、贴图或封面的再分发授权。
