# CUDA 加速游戏模拟 - 完整实现

## 概述

`simulation_cuda.py` 提供了完整的 CUDA 加速版本的游戏模拟，实现了与 `simulation.py` 相同的游戏逻辑。

## 功能特性

### ✅ 已实现功能

1. **完整游戏逻辑**
   - 初始版面生成（带权重随机抽选）
   - Ways game 消除检测
   - 得分计算（支持黄金符号、WILD、WILD1）
   - 连续消除倍数（1x, 2x, 3x, 5x）

2. **WILD1 爆炸系统**
   - 黄金符号消除时判定是否触发 WILD/WILD1
   - WILD1 整列爆炸效果
   - 爆炸列固定 ways 值计算

3. **重力和填充系统**
   - 消除后的重力下落
   - 新符号填充（支持 4 个消除阶段的不同权重）
   - C1 符号去重逻辑

4. **MY 符号映射**
   - 每次 SPIN 独立的 MY→M 映射
   - 普通 MY 和黄金 MY 的正确转换

5. **并行化**
   - 每个 CUDA 线程独立处理一次完整 SPIN
   - 支持同时运行数十万次模拟
   - 预生成所有随机数（避免 GPU RNG 复杂性）

## 安装要求

```bash
# 基础环境
pip install numpy numba

# CUDA 支持
# 确保安装了 NVIDIA GPU 驱动和 CUDA Toolkit
```

## 使用方法

### 基本使用

```python
from simulation_cuda import basegame_cuda

# 运行 10,000 次模拟
wins, cascades, wild1_triggered = basegame_cuda(10000, verbose=True)

# 分析结果
print(f"平均得分: {wins.mean():.2f}")
print(f"平均消除次数: {cascades.mean():.2f}")
print(f"WILD1 触发率: {wild1_triggered.sum() / len(wins) * 100:.2f}%")
```

### 指定参数集

```python
# 使用第 3 套参数
wins, cascades, wild1 = basegame_cuda(10000, game_set=3)
```

### 性能测试

```python
# 大规模模拟
wins, cascades, wild1 = basegame_cuda(1000000, verbose=True)
```

## 性能对比

运行 `test_cuda_vs_cpu.py` 可以对比 CUDA 和 CPU 版本：

```bash
python test_cuda_vs_cpu.py
```

预期性能提升：
- **小规模** (1,000 次): 2-5x 加速
- **中规模** (10,000 次): 5-10x 加速  
- **大规模** (100,000+ 次): 10-20x 加速

*实际加速比取决于您的 GPU 型号和 CPU 性能*

## 实现细节

### 架构设计

```
CPU 端 (Python)
├── 数据准备
│   ├── 加载游戏参数 (6 套配置)
│   ├── 预计算累积和（加速 GPU 端加权选择）
│   ├── 预生成 MY 映射（每个 SPIN 独立）
│   └── 预生成随机整数（避免 GPU RNG）
│
└── 启动 CUDA Kernel

GPU 端 (CUDA Kernel)
├── 每个线程处理一次 SPIN
│   ├── 生成初始版面
│   ├── 转换 MY 符号
│   │
│   └── 消除循环 (最多 50 次)
│       ├── 触发 WILD1 爆炸
│       ├── 检查消除匹配
│       ├── 计算得分
│       ├── 应用重力和填充
│       └── 转换新的 MY 符号
│
└── 输出结果
```

### 关键技术决策

1. **预生成随机数**  
   - 在 CPU 端生成所有随机整数  
   - 避免 GPU 端复杂的 RNG 状态管理  
   - 每个 SPIN 预留 200 个随机数（足够使用）

2. **预计算累积和**  
   - 在 CPU 端计算权重累积和  
   - GPU 端使用二分查找加速加权选择  
   - 减少 GPU 端的计算负担

3. **线程局部内存**  
   - 使用 `cuda.local.array` 存储版面状态  
   - 避免全局内存访问的延迟  
   - 每个线程独立，无需同步

4. **批量数据传输**  
   - 一次性传输所有配置到 GPU  
   - 减少 CPU-GPU 通信次数  
   - 提高整体吞吐量

## Device Functions

### 核心函数

- `cuda_normalize_symbol()` - 符号标准化（黄金→普通）
- `cuda_convert_my_symbols()` - MY 符号转换
- `cuda_check_matches()` - Ways game 消除检测
- `cuda_trigger_wild1_explosion()` - WILD1 爆炸效果
- `cuda_calculate_win()` - 得分计算
- `cuda_apply_gravity_and_fill()` - 重力下落和填充
- `cuda_weighted_choice_from_cumsum()` - 加权随机选择

### 游戏规则实现

- **符号 ID**: 0=WILD, 1=C1, 2-9=M1~M8, 10-17=黄金M, 18-25=MY, 26-33=黄金MY, 34=WILD1
- **Ways 计算**: 从左到右连续 3+ 列，支持 WILD 和 WILD1 替代
- **消除倍数**: 第 1 次=1x, 第 2 次=2x, 第 3 次=3x, 第 4+ 次=5x
- **爆炸固定值**: BaseGame 每列固定为 4

## 局限性

### 当前不支持

- **FreeGame 模式**: 由于 retrigger 机制导致每次 SPIN 的长度不固定，并行化复杂
- **详细统计**: 目前只返回总得分、消除次数和 WILD1 触发
  - CPU 版本还返回: C1 数量、各阶段得分、黄金符号统计、WILD1 组合等

### 与 CPU 版本的差异

- 由于随机数生成顺序不同，具体每次的结果会不同
- 但统计特性（平均得分、触发率等）应该非常接近
- 建议大规模模拟时使用 CUDA 版本，需要详细调试时使用 CPU 版本

## 故障排除

### CUDA 不可用

```python
import numba.cuda as cuda
print(cuda.is_available())  # 应该返回 True
print(cuda.gpus)  # 显示可用的 GPU
```

如果返回 False：
1. 检查 NVIDIA GPU 驱动是否安装
2. 检查 CUDA Toolkit 是否安装
3. 运行 `nvidia-smi` 验证 GPU 可见

### 编译错误

如果遇到 `TypingError` 或其他编译错误：
1. 确保 numba 版本 >= 0.56
2. 运行 `test_cuda_simple.py` 测试基础功能
3. 检查是否有数组索引越界

### 结果异常

如果得分或触发率明显不合理：
1. 运行 `test_cuda_vs_cpu.py` 对比统计
2. 检查是否正确加载了 `data.js`
3. 尝试减少模拟次数查看是否稳定

## 扩展建议

### 增加统计信息

修改 kernel 增加更多输出数组：

```python
@cuda.jit
def basegame_kernel(..., c1_counts, golden_stats):
    # 在循环中统计
    c1_counts[idx] = count_c1(board)
    # ...
```

### 实现 FreeGame

挑战：
1. 每次 SPIN 的消除次数不固定
2. Retrigger 机制需要动态调整
3. 可能需要使用动态并行或分阶段执行

### 优化内存访问

- 使用共享内存 (`cuda.shared.array`) 缓存常用数据
- 合并全局内存访问模式
- 减少寄存器使用以提高占用率

## 参考资料

- [Numba CUDA 文档](https://numba.readthedocs.io/en/stable/cuda/index.html)
- [CUDA C 编程指南](https://docs.nvidia.com/cuda/cuda-c-programming-guide/)
- 原始实现: `simulation.py`

## 版本历史

- **v2.0** (当前): 完整实现所有游戏逻辑
- **v1.0**: 基础框架和简化测试版本

## 贡献

欢迎提交 Issue 和 Pull Request 来改进实现！
