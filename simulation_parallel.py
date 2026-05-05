#%%
"""
多进程并行版本的游戏模拟程序 - 完全独立版本

使用 multiprocessing 来加速 basegame 和 freegame 的模拟
相比单线程版本，在多核CPU上可以获得显著的性能提升

本文件包含所有必要的函数定义，不依赖 simulation.py

【特性】
- 自动检测运行环境（Interactive 或脚本）
- 在 Interactive 环境中自动使用 subprocess 方法避免 Windows multiprocessing 问题
- 在普通脚本中使用标准 multiprocessing 获得最佳性能

【使用方法】
在任何环境中都可以直接使用：
   wins, c1_counts, ... = basegame_parallel(100000, game_set=1)  # 自动多进程
   wins, c1_counts, ... = basegame_parallel(100000, game_set=1, num_workers=4)  # 指定进程数
   wins, c1_counts, ... = basegame_parallel(100000, game_set=1, num_workers=1)  # 单进程
"""

import numpy as np
from multiprocessing import Pool, cpu_count
import time
from functools import partial
import json
from numba import njit
import subprocess
import pickle
import tempfile
import os
import sys

# ============================================================================
# 数据加载函数
# ============================================================================

def load_data(json_path='data.js'):
    """載入 data.js 中的遊戲參數"""
    with open(json_path, 'r', encoding='utf-8') as f:
        content = f.read()
        json_str = content.replace('const data = ', '').rstrip(';\n')
        data = json.loads(json_str)
    
    game_data = {}
    game_data['linkpoint'] = np.array(data['linkpoint'], dtype=np.int32)
    game_data['basewheel'] = np.array(data['basewheel'], dtype=np.int32)
    game_data['Freewheel'] = np.array(data['Freewheel'], dtype=np.int32)
    game_data['Superwheel'] = np.array(data['Superwheel'], dtype=np.int32)
    
    for i in range(1, 7):
        game_data[f'baseGameSymbol{i}'] = np.array(data[f'baseGameSymbol{i}'], dtype=np.int32)
        game_data[f'baseGameSymbolWeight{i}'] = np.array(data[f'baseGameSymbolWeight{i}'], dtype=np.int32)
        game_data[f'baseGameMY{i}'] = np.array(data[f'baseGameMY{i}'], dtype=np.int32)
        game_data[f'baseGameEX{i}'] = np.array(data[f'baseGameEX{i}'], dtype=np.int32)
        for j in range(1, 5):
            game_data[f'BaseGameDrop{i}_{j}'] = np.array(data[f'BaseGameDrop{i}_{j}'], dtype=np.int32)
    
    for i in range(1, 7):
        game_data[f'FreeGameSymbol{i}'] = np.array(data[f'FreeGameSymbol{i}'], dtype=np.int32)
        game_data[f'FreeGameSymbolWeight{i}'] = np.array(data[f'FreeGameSymbolWeight{i}'], dtype=np.int32)
        game_data[f'FreeGameMY{i}'] = np.array(data[f'FreeGameMY{i}'], dtype=np.int32)
        game_data[f'FreeGameEX{i}'] = np.array(data[f'FreeGameEX{i}'], dtype=np.int32)
        for j in range(1, 5):
            game_data[f'FreeGameDrop{i}_{j}'] = np.array(data[f'FreeGameDrop{i}_{j}'], dtype=np.int32)
    
    for i in range(1, 7):
        game_data[f'SuperFreeGameSymbol{i}'] = np.array(data[f'SuperFreeGameSymbol{i}'], dtype=np.int32)
        game_data[f'SuperFreeGameSymbolWeight{i}'] = np.array(data[f'SuperFreeGameSymbolWeight{i}'], dtype=np.int32)
        game_data[f'SuperFreeGameMY{i}'] = np.array(data[f'SuperFreeGameMY{i}'], dtype=np.int32)
        game_data[f'SuperFreeGameEX{i}'] = np.array(data[f'SuperFreeGameEX{i}'], dtype=np.int32)
        for j in range(1, 5):
            game_data[f'SuperFreeGameDrop{i}_{j}'] = np.array(data[f'SuperFreeGameDrop{i}_{j}'], dtype=np.int32)
    
    return game_data

_cached_data = None

def _get_game_data():
    """獲取或緩存遊戲數據"""
    global _cached_data
    if _cached_data is None:
        _cached_data = load_data()
    return _cached_data

# ============================================================================
# Interactive 环境辅助函数
# ============================================================================

def _is_interactive():
    """检测是否在交互式环境中运行"""
    try:
        # 检查是否在 IPython/Jupyter 环境
        get_ipython()
        return True
    except NameError:
        return False

def _run_via_subprocess(function_name, args_dict):
    """
    通过 subprocess 运行函数（用于 Interactive 环境）
    
    Args:
        function_name: 要运行的函数名 ('basegame', 'freegame', 'superfreegame')
        args_dict: 函数参数字典
    
    Returns:
        函数返回值
    """
    # 获取当前工作目录（而不是 __file__，因为在 Interactive 中可能不存在）
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        # 如果 __file__ 未定义（如在 Interactive 中），使用当前工作目录
        current_dir = os.getcwd()
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
        script_path = f.name
        
        # 构建参数字符串
        args_str = ', '.join([f'{k}={repr(v)}' for k, v in args_dict.items()])
        
        f.write(f'''
import sys
import os
import pickle
import numpy as np

# Add current directory to path
sys.path.insert(0, r"{current_dir}")
os.chdir(r"{current_dir}")

from simulation_parallel import basegame_parallel, freegame_parallel, superfreegame_parallel

if __name__ == '__main__':
    if '{function_name}' == 'basegame':
        results = basegame_parallel({args_str}, _force_multiprocess=True)
    elif '{function_name}' == 'freegame':
        results = freegame_parallel({args_str}, _force_multiprocess=True)
    elif '{function_name}' == 'superfreegame':
        results = superfreegame_parallel({args_str}, _force_multiprocess=True)
    
    with open(r"{script_path}.pkl", "wb") as pkl_file:
        pickle.dump(results, pkl_file)
''')
    
    try:
        verbose = args_dict.get('verbose', True)
        if verbose:
            n = args_dict.get('n', 'unknown')
            num_workers = args_dict.get('num_workers', 'auto')
            print(f"Starting multiprocess simulation via subprocess... (n={n:,}, workers={num_workers})")
        
        result = subprocess.run(
            [sys.executable, script_path],
            cwd=current_dir,
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        
        if result.returncode != 0:
            print("Error output:")
            print(result.stderr)
            raise RuntimeError(f"Simulation failed: {result.stderr}")
        
        if verbose and result.stdout:
            print(result.stdout)
        
        pkl_path = script_path + '.pkl'
        with open(pkl_path, 'rb') as f:
            results = pickle.load(f)
        
        os.unlink(pkl_path)
        return results
        
    finally:
        if os.path.exists(script_path):
            os.unlink(script_path)

# ============================================================================
# Numba 加速的核心游戏逻辑函数
# ============================================================================

@njit
def weighted_choice(weights):
    """使用權重進行隨機抽選，返回索引"""
    total = np.sum(weights)
    if total == 0:
        return 0
    r = np.random.randint(0, total)
    cumsum = 0
    for i in range(len(weights)):
        cumsum += weights[i]
        if r < cumsum:
            return i
    return len(weights) - 1

@njit
def generate_initial_board(symbols, weights):
    """生成初始 4x5 版面"""
    board = np.zeros((4, 5), dtype=np.int32)
    for col in range(5):
        start_pos = weighted_choice(weights[col])
        reel_len = len(symbols[col])
        for row in range(4):
            board[row, col] = symbols[col][(start_pos + row) % reel_len]
    return board

@njit
def normalize_symbol(symbol):
    """將符號標準化：黃金版本轉為對應的普通版本"""
    if 10 <= symbol <= 17:
        return symbol - 8
    elif 26 <= symbol <= 33:
        return symbol - 8
    else:
        return symbol

@njit
def check_matches(board):
    """檢查 ways game 的消除匹配"""
    matches = np.zeros((4, 5), dtype=np.bool_)
    for symbol in range(2, 34):
        if symbol == 0 or symbol == 34:
            continue
        if 10 <= symbol <= 17:
            continue
        if 26 <= symbol <= 33:
            continue
        
        col_counts = np.zeros(5, dtype=np.int32)
        for row in range(4):
            for col in range(5):
                board_symbol = board[row, col]
                norm_symbol = normalize_symbol(board_symbol)
                if norm_symbol == symbol or board_symbol == 0 or board_symbol == 34:
                    col_counts[col] += 1
        
        length = 0
        for col in range(5):
            if col_counts[col] > 0:
                length += 1
            else:
                break
        
        if length >= 3:
            for row in range(4):
                for col in range(length):
                    board_symbol = board[row, col]
                    norm_symbol = normalize_symbol(board_symbol)
                    if norm_symbol == symbol or board_symbol == 0 or board_symbol == 34:
                        matches[row, col] = True
    return matches

@njit
def calculate_win(board, matches, linkpoint, exploded_cols):
    """計算 ways game 的得分"""
    explosion_values = np.array([4, 4, 4, 4, 4], dtype=np.int32)
    total_win = 0
    
    for symbol in range(2, 10):
        col_counts = np.zeros(5, dtype=np.int32)
        for row in range(4):
            for col in range(5):
                if matches[row, col]:
                    board_symbol = board[row, col]
                    norm_symbol = normalize_symbol(board_symbol)
                    if norm_symbol == symbol or board_symbol == 0 or board_symbol == 34:
                        col_counts[col] += 1
        
        length = 0
        for col in range(5):
            if col_counts[col] > 0:
                length += 1
            else:
                break
        
        if length >= 3:
            ways = 1
            for col in range(length):
                if exploded_cols[col]:
                    ways *= explosion_values[col]
                else:
                    ways *= col_counts[col]
            
            link_idx = min(length - 3, 2)
            symbol_idx = symbol - 2
            base_win = linkpoint[link_idx, symbol_idx]
            total_win += ways * base_win
    
    return total_win

@njit
def calculate_win_freegame(board, matches, linkpoint, exploded_cols):
    """計算 ways game 的得分 (FreeGame版本)"""
    explosion_cumulative_values = np.array([5, 6, 8, 10, 15], dtype=np.int32)
    total_win = 0
    
    for symbol in range(2, 10):
        col_counts = np.zeros(5, dtype=np.int32)
        for row in range(4):
            for col in range(5):
                if matches[row, col]:
                    board_symbol = board[row, col]
                    norm_symbol = normalize_symbol(board_symbol)
                    if norm_symbol == symbol or board_symbol == 0 or board_symbol == 34:
                        col_counts[col] += 1
        
        length = 0
        for col in range(5):
            if col_counts[col] > 0:
                length += 1
            else:
                break
        
        if length >= 3:
            ways = 1
            exploded_in_match = 0
            for col in range(length):
                if exploded_cols[col]:
                    ways *= explosion_cumulative_values[exploded_in_match]
                    exploded_in_match += 1
                else:
                    ways *= col_counts[col]
            
            link_idx = min(length - 3, 2)
            symbol_idx = symbol - 2
            base_win = linkpoint[link_idx, symbol_idx]
            total_win += ways * base_win
    
    return total_win

@njit
def trigger_wild1_explosion(board):
    """將版面上的 WILD1 標記轉換為整列爆炸"""
    exploded_cols = np.zeros(5, dtype=np.bool_)
    for col in range(5):
        has_wild1 = False
        for row in range(4):
            if board[row, col] == 34:
                has_wild1 = True
                break
        if has_wild1:
            exploded_cols[col] = True
            for row in range(4):
                if board[row, col] != 1:
                    board[row, col] = 0
    return board, exploded_cols

@njit
def apply_gravity_and_fill(board, matches, drop_weights, cascade_count, ex_weights):
    """應用重力並填充新符號"""
    wild_positions = np.zeros((4, 5), dtype=np.int32)
    wild1_positions = np.zeros((4, 5), dtype=np.int32)
    cascade_idx = min(cascade_count, 3) + 1
    
    for col in range(5):
        has_golden = False
        for row in range(4):
            if matches[row, col]:
                symbol = board[row, col]
                if (10 <= symbol <= 17) or (26 <= symbol <= 33):
                    has_golden = True
                    break
        
        if has_golden:
            trigger_weight = ex_weights[col, cascade_idx]
            no_trigger_weight = ex_weights[col, 0]
            weights = np.array([trigger_weight, no_trigger_weight], dtype=np.int32)
            result = weighted_choice(weights)
            
            for row in range(4):
                if matches[row, col]:
                    symbol = board[row, col]
                    if (10 <= symbol <= 17) or (26 <= symbol <= 33):
                        if result == 0:
                            wild1_positions[row, col] = 1
                        else:
                            wild_positions[row, col] = 1
    
    for col in range(5):
        remaining = []
        for row in range(4):
            if not matches[row, col]:
                remaining.append(board[row, col])
        
        wild_count = 0
        wild1_count = 0
        for row in range(4):
            if wild_positions[row, col] == 1:
                wild_count += 1
            if wild1_positions[row, col] == 1:
                wild1_count += 1
        
        has_c1 = False
        for symbol in remaining:
            if symbol == 1:
                has_c1 = True
                break
        
        need_fill = 4 - len(remaining)
        new_symbols = []
        
        for _ in range(wild1_count):
            new_symbols.append(34)
        for _ in range(wild_count):
            new_symbols.append(0)
        
        remaining_fill = need_fill - wild1_count - wild_count
        for _ in range(remaining_fill):
            symbol_id = weighted_choice(drop_weights[col])
            if has_c1 and symbol_id == 1:
                symbol_id = 18
            elif symbol_id == 1:
                has_c1 = True
            new_symbols.append(symbol_id)
        
        new_col = new_symbols + remaining
        for row in range(4):
            board[row, col] = new_col[row]
    
    return board

@njit
def generate_my_mapping(my_weights):
    """生成一次SPIN使用的MY1~MY8到M1~M8的映射"""
    my_to_m = np.zeros(8, dtype=np.int32)
    available = np.ones(8, dtype=np.bool_)
    for my_idx in range(8):
        valid_weights = my_weights.copy()
        for m_idx in range(8):
            if not available[m_idx]:
                valid_weights[m_idx] = 0
        m_idx = weighted_choice(valid_weights)
        my_to_m[my_idx] = m_idx
        available[m_idx] = False
    return my_to_m

@njit
def convert_my_symbols(board, my_to_m):
    """使用預定義的映射轉換 my 符號為 m 符號"""
    for row in range(4):
        for col in range(5):
            symbol = board[row, col]
            if 18 <= symbol <= 25:
                my_idx = symbol - 18
                m_idx = my_to_m[my_idx]
                board[row, col] = 2 + m_idx
            elif 26 <= symbol <= 33:
                my_idx = symbol - 26
                m_idx = my_to_m[my_idx]
                board[row, col] = 10 + m_idx
    return board

@njit
def count_c1(board):
    """統計版面上的C1數量"""
    count = 0
    for row in range(4):
        for col in range(5):
            if board[row, col] == 1:
                count += 1
    return count

@njit
def play_one_spin(symbols, weights, drop_weights_list, linkpoint, my_weights, ex_weights):
    """進行一次遊戲旋轉"""
    board = generate_initial_board(symbols, weights)
    my_to_m = generate_my_mapping(my_weights)
    board = convert_my_symbols(board, my_to_m)
    
    total_win = 0
    cascade_count = 0
    max_cascades = 50
    cascade_wins = np.zeros(4, dtype=np.int32)
    golden_appeared = 0
    golden_eliminated = 0
    has_wild1 = 0
    wild1_combos = np.zeros(5, dtype=np.int32)
    
    while cascade_count < max_cascades:
        for row in range(4):
            for col in range(5):
                symbol = board[row, col]
                if (10 <= symbol <= 17) or (26 <= symbol <= 33):
                    golden_appeared += 1
        
        board, exploded_cols = trigger_wild1_explosion(board)
        
        wild1_count = 0
        if exploded_cols[1]:
            wild1_count += 1
        if exploded_cols[2]:
            wild1_count += 1
        if exploded_cols[3]:
            wild1_count += 1
        
        if wild1_count == 1:
            wild1_combos[0] += 1
        elif wild1_count == 3:
            wild1_combos[4] += 1
        elif wild1_count == 2:
            if exploded_cols[1] and exploded_cols[2]:
                wild1_combos[1] += 1
            elif exploded_cols[2] and exploded_cols[3]:
                wild1_combos[2] += 1
            elif exploded_cols[1] and exploded_cols[3]:
                wild1_combos[3] += 1
        
        if np.any(exploded_cols):
            has_wild1 = 1
        
        matches = check_matches(board)
        if not np.any(matches):
            break
        
        for row in range(4):
            for col in range(5):
                if matches[row, col]:
                    symbol = board[row, col]
                    if (10 <= symbol <= 17) or (26 <= symbol <= 33):
                        golden_eliminated += 1
        
        win = calculate_win(board, matches, linkpoint, exploded_cols)
        
        if cascade_count == 0:
            multiplier = 1
        elif cascade_count == 1:
            multiplier = 2
        elif cascade_count == 2:
            multiplier = 3
        else:
            multiplier = 5
        
        win_with_multiplier = win * multiplier
        total_win += win_with_multiplier
        cascade_idx = min(cascade_count, 3)
        cascade_wins[cascade_idx] += win_with_multiplier
        
        drop_idx = min(cascade_count, 3)
        drop_weights = drop_weights_list[drop_idx]
        board = apply_gravity_and_fill(board, matches, drop_weights, cascade_count, ex_weights)
        board = convert_my_symbols(board, my_to_m)
        cascade_count += 1
    
    c1_count = np.sum(board == 1)
    return total_win, cascade_count, c1_count, cascade_wins, golden_appeared, golden_eliminated, has_wild1, wild1_combos

@njit
def play_one_spin_freegame(symbols, weights, drop_weights_list, linkpoint, my_weights, ex_weights, cascade_multipliers):
    """進行一次FreeGame旋轉"""
    board = generate_initial_board(symbols, weights)
    my_to_m = generate_my_mapping(my_weights)
    board = convert_my_symbols(board, my_to_m)
    
    total_win = 0
    cascade_count = 0
    max_cascades = 50
    wild1_combos = np.zeros(5, dtype=np.int32)
    
    while cascade_count < max_cascades:
        board, exploded_cols = trigger_wild1_explosion(board)
        
        wild1_count = 0
        if exploded_cols[1]:
            wild1_count += 1
        if exploded_cols[2]:
            wild1_count += 1
        if exploded_cols[3]:
            wild1_count += 1
        
        if wild1_count == 1:
            wild1_combos[0] += 1
        elif wild1_count == 3:
            wild1_combos[4] += 1
        elif wild1_count == 2:
            if exploded_cols[1] and exploded_cols[2]:
                wild1_combos[1] += 1
            elif exploded_cols[2] and exploded_cols[3]:
                wild1_combos[2] += 1
            elif exploded_cols[1] and exploded_cols[3]:
                wild1_combos[3] += 1
        
        matches = check_matches(board)
        if not np.any(matches):
            break
        
        win = calculate_win_freegame(board, matches, linkpoint, exploded_cols)
        multiplier_idx = min(cascade_count, 3)
        multiplier = cascade_multipliers[multiplier_idx]
        total_win += win * multiplier
        
        drop_idx = min(cascade_count, 3)
        drop_weights = drop_weights_list[drop_idx]
        board = apply_gravity_and_fill(board, matches, drop_weights, cascade_count, ex_weights)
        board = convert_my_symbols(board, my_to_m)
        cascade_count += 1
    
    return total_win, cascade_count, board, wild1_combos

@njit
def run_simulation(num_spins, basewheel, all_symbols, all_weights, all_drop_weights_list, 
                   linkpoint, all_my_weights, all_ex_weights):
    """運行 N 次模擬"""
    wins = np.zeros(num_spins, dtype=np.int32)
    cascades = np.zeros(num_spins, dtype=np.int32)
    c1_counts = np.zeros(num_spins, dtype=np.int32)
    cascade_wins_matrix = np.zeros((num_spins, 4), dtype=np.int32)
    golden_stats_matrix = np.zeros((num_spins, 2), dtype=np.int32)
    wild1_triggered = np.zeros(num_spins, dtype=np.int32)
    wild1_combos_matrix = np.zeros((num_spins, 5), dtype=np.int32)
    
    game_set_indices = np.zeros(num_spins, dtype=np.int32)
    for i in range(num_spins):
        game_set_indices[i] = weighted_choice(basewheel)
    
    for i in range(num_spins):
        game_set_idx = game_set_indices[i]
        symbols = all_symbols[game_set_idx]
        weights = all_weights[game_set_idx]
        drop_weights_list = all_drop_weights_list[game_set_idx]
        my_weights = all_my_weights[game_set_idx]
        ex_weights = all_ex_weights[game_set_idx]
        
        result = play_one_spin(symbols, weights, drop_weights_list, 
                              linkpoint, my_weights, ex_weights)
        wins[i] = result[0]
        cascades[i] = result[1]
        c1_counts[i] = result[2]
        cascade_wins_matrix[i, 0] = result[3][0]
        cascade_wins_matrix[i, 1] = result[3][1]
        cascade_wins_matrix[i, 2] = result[3][2]
        cascade_wins_matrix[i, 3] = result[3][3]
        golden_stats_matrix[i, 0] = result[4]
        golden_stats_matrix[i, 1] = result[5]
        wild1_triggered[i] = result[6]
        wild1_combos_matrix[i, 0] = result[7][0]
        wild1_combos_matrix[i, 1] = result[7][1]
        wild1_combos_matrix[i, 2] = result[7][2]
        wild1_combos_matrix[i, 3] = result[7][3]
        wild1_combos_matrix[i, 4] = result[7][4]
    
    return wins, cascades, c1_counts, cascade_wins_matrix, golden_stats_matrix, wild1_triggered, wild1_combos_matrix

# ============================================================================
# 多进程并行函数
# ============================================================================

def basegame_parallel(n, game_set=None, verbose=True, num_workers=None, c=1, _force_multiprocess=False):
    """
    执行 n 次 base game 模拟（多进程并行版本）
    
    自动检测运行环境：
    - 在 Interactive 环境中且 num_workers > 1 时，使用 subprocess 方法
    - 在普通脚本中或 num_workers == 1 时，使用标准 multiprocessing
    
    参数:
        n: 模拟次数
        game_set: 指定使用哪一套资料 (1-6)，None 则每次spin根据 basewheel 随机选择
        verbose: 是否显示统计资讯
        num_workers: 使用的进程数，None 表示使用 CPU 核心数
        c: 分批次数，用于避免大规模模拟时的内存问题（默认为1，不分批）
        _force_multiprocess: 内部参数，强制使用 multiprocessing（用于 subprocess 调用）
    
    返回:
        wins: numpy array [n] - 每次的总得分
        c1_counts: numpy array [n] - 每次最终版面的C1数量
        cascade_wins_matrix: numpy array [n][4] - 每次各消除阶段的得分
        golden_stats_matrix: numpy array [n][2] - [出现数, 消除数]
        cascades: numpy array [n] - 每次的消除次数
        wild1_triggered: numpy array [n] - 每次是否触发过WILD1
        wild1_combos_matrix: numpy array [n][5] - 每次WILD1列组合次数
    """
    if num_workers is None:
        num_workers = cpu_count()
    
    # 如果 c > 1，则分批运行
    if c > 1:
        batch_size = n // c
        remaining = n % c
        
        all_wins = []
        all_c1_counts = []
        all_cascade_wins = []
        all_golden_stats = []
        all_cascades = []
        all_wild1_triggered = []
        all_wild1_combos = []
        
        if verbose:
            print(f"分批运行: 共 {n:,} 次模拟，分为 {c} 批")
            overall_start_time = time.time()
        
        for i in range(c):
            current_batch = batch_size + (1 if i < remaining else 0)
            if verbose:
                print(f"\n=== 批次 {i+1}/{c}: {current_batch:,} 次模拟 ===")
            
            # 递归调用，但 c=1 避免无限递归
            wins, c1_counts, cascade_wins, golden_stats, cascades, wild1_triggered, wild1_combos = \
                basegame_parallel(current_batch, game_set=game_set, verbose=verbose, 
                                num_workers=num_workers, c=1, _force_multiprocess=_force_multiprocess)
            
            all_wins.append(wins)
            all_c1_counts.append(c1_counts)
            all_cascade_wins.append(cascade_wins)
            all_golden_stats.append(golden_stats)
            all_cascades.append(cascades)
            all_wild1_triggered.append(wild1_triggered)
            all_wild1_combos.append(wild1_combos)
        
        # 合并所有批次的结果
        final_wins = np.concatenate(all_wins)
        final_c1_counts = np.concatenate(all_c1_counts)
        final_cascade_wins = np.vstack(all_cascade_wins)
        final_golden_stats = np.vstack(all_golden_stats)
        final_cascades = np.concatenate(all_cascades)
        final_wild1_triggered = np.concatenate(all_wild1_triggered)
        final_wild1_combos = np.vstack(all_wild1_combos)
        
        if verbose:
            overall_end_time = time.time()
            overall_elapsed = overall_end_time - overall_start_time
            print(f"\n{'='*60}")
            print(f"所有批次完成！")
            print(f"总模拟次数: {n:,}")
            print(f"总耗时: {overall_elapsed:.2f}秒")
            print(f"每秒模拟次数: {n/overall_elapsed:,.0f}")
            print(f"总得分: {np.sum(final_wins):,}")
            print(f"平均得分: {np.mean(final_wins):.2f}")
            print(f"最高得分: {np.max(final_wins):,}")
            print(f"最低得分: {np.min(final_wins):,}")
            print(f"平均c1数量: {np.mean(final_c1_counts):.2f}")
            print(f"WILD1触发率: {np.sum(final_wild1_triggered)/n*100:.2f}%")
            print(f"{'='*60}")
        
        return final_wins, final_c1_counts, final_cascade_wins, final_golden_stats, \
               final_cascades, final_wild1_triggered, final_wild1_combos
    
    # 在 Interactive 环境中且需要多进程时，使用 subprocess 方法
    if not _force_multiprocess and _is_interactive() and num_workers > 1:
        return _run_via_subprocess('basegame', {
            'n': n,
            'game_set': game_set,
            'verbose': verbose,
            'num_workers': num_workers
        })
    
    # 准备数据
    data = _get_game_data()
    linkpoint = data['linkpoint']
    
    if game_set is not None:
        # 指定参数集
        symbols = data[f'baseGameSymbol{game_set}']
        weights = data[f'baseGameSymbolWeight{game_set}']
        my_weights = data[f'baseGameMY{game_set}']
        ex_weights = data[f'baseGameEX{game_set}']
        
        drop_weights_list = np.zeros((4, 5, 34), dtype=np.int32)
        for i in range(4):
            drop_weights_list[i] = data[f'BaseGameDrop{game_set}_{i+1}']
        
        all_symbols = np.zeros((6, 5, 150), dtype=np.int32)
        all_weights = np.zeros((6, 5, 150), dtype=np.int32)
        all_drop_weights_list = np.zeros((6, 4, 5, 34), dtype=np.int32)
        all_my_weights = np.zeros((6, 8), dtype=np.int32)
        all_ex_weights = np.zeros((6, 5, 5), dtype=np.int32)
        
        all_symbols[game_set-1] = symbols
        all_weights[game_set-1] = weights
        all_drop_weights_list[game_set-1] = drop_weights_list
        all_my_weights[game_set-1] = my_weights
        all_ex_weights[game_set-1] = ex_weights
        
        basewheel = np.zeros(6, dtype=np.int32)
        basewheel[game_set-1] = 1
        
        if verbose:
            print(f"执行 {n:,} 次 base game 模拟 (资料集 {game_set}) - 使用 {num_workers} 个进程")
    else:
        # 每次spin根据basewheel抽选
        all_symbols = np.zeros((6, 5, 150), dtype=np.int32)
        all_weights = np.zeros((6, 5, 150), dtype=np.int32)
        all_drop_weights_list = np.zeros((6, 4, 5, 34), dtype=np.int32)
        all_my_weights = np.zeros((6, 8), dtype=np.int32)
        all_ex_weights = np.zeros((6, 5, 5), dtype=np.int32)
        
        for game_idx in range(6):
            game_num = game_idx + 1
            all_symbols[game_idx] = data[f'baseGameSymbol{game_num}']
            all_weights[game_idx] = data[f'baseGameSymbolWeight{game_num}']
            all_my_weights[game_idx] = data[f'baseGameMY{game_num}']
            all_ex_weights[game_idx] = data[f'baseGameEX{game_num}']
            
            for i in range(4):
                all_drop_weights_list[game_idx][i] = data[f'BaseGameDrop{game_num}_{i+1}']
        
        basewheel = data['basewheel']
        
        if verbose:
            print(f"执行 {n:,} 次 base game 模拟 (每次spin根据basewheel抽选) - 使用 {num_workers} 个进程")
    
    if verbose:
        start_time = time.time()
    
    # 如果只使用1个进程，直接调用单进程版本（避免multiprocessing问题）
    if num_workers == 1:
        if verbose:
            print("  （使用单进程模式）")
        wins, cascades, c1_counts, cascade_wins_matrix, golden_stats_matrix, wild1_triggered, wild1_combos_matrix = \
            run_simulation(n, basewheel, all_symbols, all_weights, 
                          all_drop_weights_list, linkpoint, all_my_weights, all_ex_weights)
    else:
        # 多进程模式
        # 分割任务到多个进程
        batch_size = max(1, n // num_workers)
        batches = []
        remaining = n
        
        for i in range(num_workers):
            if i == num_workers - 1:
                # 最后一个进程处理剩余的所有任务
                batch_n = remaining
            else:
                batch_n = batch_size
                remaining -= batch_n
            
            if batch_n > 0:
                batches.append(batch_n)
        
        # 创建进程池并执行
        worker_func = partial(
            _run_basegame_batch,
            basewheel=basewheel,
            all_symbols=all_symbols,
            all_weights=all_weights,
            all_drop_weights_list=all_drop_weights_list,
            linkpoint=linkpoint,
            all_my_weights=all_my_weights,
            all_ex_weights=all_ex_weights
        )
        
        with Pool(processes=num_workers) as pool:
            results = pool.map(worker_func, batches)
        
        # 合并结果
        wins = np.concatenate([r[0] for r in results])
        cascades = np.concatenate([r[1] for r in results])
        c1_counts = np.concatenate([r[2] for r in results])
        cascade_wins_matrix = np.vstack([r[3] for r in results])
        golden_stats_matrix = np.vstack([r[4] for r in results])
        wild1_triggered = np.concatenate([r[5] for r in results])
        wild1_combos_matrix = np.vstack([r[6] for r in results])
    
    if verbose:
        end_time = time.time()
        elapsed = end_time - start_time
        print(f"模拟完成，耗时: {elapsed:.2f}秒")
        print(f"每秒模拟次数: {n/elapsed:,.0f}")
        print(f"总得分: {np.sum(wins):,}")
        print(f"平均得分: {np.mean(wins):.2f}")
        print(f"最高得分: {np.max(wins):,}")
        print(f"最低得分: {np.min(wins):,}")
        print(f"平均c1数量: {np.mean(c1_counts):.2f}")
        print(f"WILD1触发率: {np.sum(wild1_triggered)/n*100:.2f}%")
    
    return wins, c1_counts, cascade_wins_matrix, golden_stats_matrix, cascades, wild1_triggered, wild1_combos_matrix


def _run_basegame_batch(batch_n, basewheel, all_symbols, all_weights, 
                        all_drop_weights_list, linkpoint, all_my_weights, all_ex_weights):
    """
    在单个进程中执行一批base game模拟
    
    返回: (wins, cascades, c1_counts, cascade_wins_matrix, golden_stats_matrix, wild1_triggered, wild1_combos_matrix)
    """
    return run_simulation(
        batch_n, basewheel, all_symbols, all_weights,
        all_drop_weights_list, linkpoint, all_my_weights, all_ex_weights
    )


def freegame_parallel(n, cascade_multipliers=None, game_set=None, verbose=True, num_workers=None, c=1, _force_multiprocess=False):
    """
    执行 n 次 Free Game 模拟（多进程并行版本）
    
    自动检测运行环境：
    - 在 Interactive 环境中且 num_workers > 1 时，使用 subprocess 方法
    - 在普通脚本中或 num_workers == 1 时，使用标准 multiprocessing
    
    参数:
        n: 执行次数
        cascade_multipliers: 消除倍数 [4] - [第0次, 第1次, 第2次, 第3+次]，预设 [2,4,6,10]
        game_set: 指定使用哪一套资料 (1-6)，None 则每次spin根据 Freewheel 随机选择
        verbose: 是否显示统计资讯
        num_workers: 使用的进程数，None 表示使用 CPU 核心数
        c: 分批次数，用于避免大规模模拟时的内存问题（默认为1，不分批）
        _force_multiprocess: 内部参数，强制使用 multiprocessing
    
    返回:
        wins: numpy array [n] - 每场的总得分
        spins: numpy array [n] - 每场的总spin次数
        cascades_matrix: numpy array [n][50] - 每场每次spin的消除数
        wild1_combos_matrix: numpy array [n][5] - 每场WILD1组合次数
    """
    if num_workers is None:
        num_workers = cpu_count()
    
    # 预设消除倍数
    if cascade_multipliers is None:
        cascade_multipliers = np.array([2, 4, 6, 10], dtype=np.int32)
    else:
        cascade_multipliers = np.array(cascade_multipliers, dtype=np.int32)
    
    # 如果 c > 1，则分批运行
    if c > 1:
        batch_size = n // c
        remaining = n % c
        
        all_wins = []
        all_spins = []
        all_cascades = []
        all_wild1_combos = []
        
        if verbose:
            print(f"分批运行: 共 {n:,} 次模拟，分为 {c} 批")
            overall_start_time = time.time()
        
        for i in range(c):
            current_batch = batch_size + (1 if i < remaining else 0)
            if verbose:
                print(f"\n=== 批次 {i+1}/{c}: {current_batch:,} 次模拟 ===")
            
            # 递归调用，但 c=1 避免无限递归
            wins, spins, cascades, wild1_combos = \
                freegame_parallel(current_batch, cascade_multipliers=cascade_multipliers, 
                                game_set=game_set, verbose=verbose, num_workers=num_workers, 
                                c=1, _force_multiprocess=_force_multiprocess)
            
            all_wins.append(wins)
            all_spins.append(spins)
            all_cascades.append(cascades)
            all_wild1_combos.append(wild1_combos)
        
        # 合并所有批次的结果
        final_wins = np.concatenate(all_wins)
        final_spins = np.concatenate(all_spins)
        final_cascades = np.vstack(all_cascades)
        final_wild1_combos = np.vstack(all_wild1_combos)
        
        if verbose:
            overall_end_time = time.time()
            overall_elapsed = overall_end_time - overall_start_time
            print(f"\n{'='*60}")
            print(f"所有批次完成！")
            print(f"总模拟次数: {n:,}")
            print(f"总耗时: {overall_elapsed:.2f}秒")
            print(f"每秒模拟次数: {n/overall_elapsed:,.0f}")
            print(f"总得分: {np.sum(final_wins):,}")
            print(f"平均得分: {np.mean(final_wins):.2f}")
            print(f"最高得分: {np.max(final_wins):,}")
            print(f"最低得分: {np.min(final_wins):,}")
            print(f"平均spin次数: {np.mean(final_spins):.2f}")
            print(f"{'='*60}")
        
        return final_wins, final_spins, final_cascades, final_wild1_combos
    
    # 在 Interactive 环境中且需要多进程时，使用 subprocess 方法
    if not _force_multiprocess and _is_interactive() and num_workers > 1:
        return _run_via_subprocess('freegame', {
            'n': n,
            'cascade_multipliers': cascade_multipliers.tolist() if isinstance(cascade_multipliers, np.ndarray) else cascade_multipliers,
            'game_set': game_set,
            'verbose': verbose,
            'num_workers': num_workers
        })
    
    data = _get_game_data()
    linkpoint = data['linkpoint']
    
    # 准备参数
    if game_set is not None:
        # 指定参数集
        symbols = data[f'FreeGameSymbol{game_set}']
        weights = data[f'FreeGameSymbolWeight{game_set}']
        my_weights = data[f'FreeGameMY{game_set}']
        ex_weights = data[f'FreeGameEX{game_set}']
        
        drop_weights_list = np.zeros((4, 5, 34), dtype=np.int32)
        for i in range(4):
            drop_weights_list[i] = data[f'FreeGameDrop{game_set}_{i+1}']
        
        all_symbols = np.zeros((6, 5, 150), dtype=np.int32)
        all_weights = np.zeros((6, 5, 150), dtype=np.int32)
        all_drop_weights_list = np.zeros((6, 4, 5, 34), dtype=np.int32)
        all_my_weights = np.zeros((6, 8), dtype=np.int32)
        all_ex_weights = np.zeros((6, 5, 5), dtype=np.int32)
        
        all_symbols[game_set-1] = symbols
        all_weights[game_set-1] = weights
        all_drop_weights_list[game_set-1] = drop_weights_list
        all_my_weights[game_set-1] = my_weights
        all_ex_weights[game_set-1] = ex_weights
        
        freewheel = np.zeros(6, dtype=np.int32)
        freewheel[game_set-1] = 1
        
        if verbose:
            print(f"执行 {n:,} 次 Free Game 模拟 (资料集 {game_set}) - 使用 {num_workers} 个进程")
    else:
        # 每次spin根据Freewheel抽选
        all_symbols = np.zeros((6, 5, 150), dtype=np.int32)
        all_weights = np.zeros((6, 5, 150), dtype=np.int32)
        all_drop_weights_list = np.zeros((6, 4, 5, 34), dtype=np.int32)
        all_my_weights = np.zeros((6, 8), dtype=np.int32)
        all_ex_weights = np.zeros((6, 5, 5), dtype=np.int32)
        
        for game_idx in range(6):
            game_num = game_idx + 1
            all_symbols[game_idx] = data[f'FreeGameSymbol{game_num}']
            all_weights[game_idx] = data[f'FreeGameSymbolWeight{game_num}']
            all_my_weights[game_idx] = data[f'FreeGameMY{game_num}']
            all_ex_weights[game_idx] = data[f'FreeGameEX{game_num}']
            
            for i in range(4):
                all_drop_weights_list[game_idx][i] = data[f'FreeGameDrop{game_num}_{i+1}']
        
        freewheel = data['Freewheel']
        
        if verbose:
            print(f"执行 {n:,} 次 Free Game 模拟 (每次spin根据Freewheel抽选) - 使用 {num_workers} 个进程")
    
    if verbose:
        start_time = time.time()
    
    # 如果只使用1个进程，直接调用单进程版本（避免multiprocessing问题）
    if num_workers == 1:
        if verbose:
            print("  （使用单进程模式）")
        wins, spins, cascades_matrix, wild1_combos_matrix = \
            _run_freegame_batch(n, freewheel, all_symbols, all_weights,
                               all_drop_weights_list, linkpoint, all_my_weights,
                               all_ex_weights, cascade_multipliers)
    else:
        # 多进程模式
        # 分割任务到多个进程
        batch_size = max(1, n // num_workers)
        batches = []
        remaining = n
        
        for i in range(num_workers):
            if i == num_workers - 1:
                batch_n = remaining
            else:
                batch_n = batch_size
                remaining -= batch_n
            
            if batch_n > 0:
                batches.append(batch_n)
        
        # 创建进程池并执行
        worker_func = partial(
            _run_freegame_batch,
            freewheel=freewheel,
            all_symbols=all_symbols,
            all_weights=all_weights,
            all_drop_weights_list=all_drop_weights_list,
            linkpoint=linkpoint,
            all_my_weights=all_my_weights,
            all_ex_weights=all_ex_weights,
            cascade_multipliers=cascade_multipliers
        )
        
        with Pool(processes=num_workers) as pool:
            results = pool.map(worker_func, batches)
        
        # 合并结果
        wins = np.concatenate([r[0] for r in results])
        spins = np.concatenate([r[1] for r in results])
        cascades_matrix = np.vstack([r[2] for r in results])
        wild1_combos_matrix = np.vstack([r[3] for r in results])
    
    if verbose:
        end_time = time.time()
        elapsed = end_time - start_time
        print(f"模拟完成，耗时: {elapsed:.2f}秒")
        print(f"每秒模拟次数: {n/elapsed:,.2f}")
        print(f"总得分: {np.sum(wins):,}")
        print(f"平均得分: {np.mean(wins):.2f}")
        print(f"最高得分: {np.max(wins):,}")
        print(f"最低得分: {np.min(wins):,}")
        print(f"平均spin次数: {np.mean(spins):.2f}")
        print(f"最多spin次数: {np.max(spins)}")
        print(f"最少spin次数: {np.min(spins)}")
    
    return wins, spins, cascades_matrix, wild1_combos_matrix


def _run_freegame_batch(batch_n, freewheel, all_symbols, all_weights,
                        all_drop_weights_list, linkpoint, all_my_weights, 
                        all_ex_weights, cascade_multipliers):
    """
    在单个进程中执行一批free game模拟
    
    返回: (wins, spins, cascades_matrix, wild1_combos_matrix)
    """
    wins = np.zeros(batch_n, dtype=np.int32)
    spins = np.zeros(batch_n, dtype=np.int32)
    cascades_matrix = np.full((batch_n, 50), -1, dtype=np.int32)
    wild1_combos_matrix = np.zeros((batch_n, 5), dtype=np.int32)
    
    for fg_idx in range(batch_n):
        # 每场Free Game的初始设定
        remaining_spins = 10
        fg_total_spins = 0
        fg_total_win = 0
        
        # 执行该场Free Game
        while remaining_spins > 0 and fg_total_spins < 50:
            # 抽选参数集
            game_set_idx = weighted_choice(freewheel)
            
            symbols = all_symbols[game_set_idx]
            weights = all_weights[game_set_idx]
            drop_weights_list = all_drop_weights_list[game_set_idx]
            my_weights = all_my_weights[game_set_idx]
            ex_weights = all_ex_weights[game_set_idx]
            
            # 执行一次spin
            win, cascade, final_board, wild1_combos = play_one_spin_freegame(
                symbols, weights, drop_weights_list,
                linkpoint, my_weights, ex_weights, cascade_multipliers
            )
            
            fg_total_win += win
            cascades_matrix[fg_idx, fg_total_spins] = cascade
            wild1_combos_matrix[fg_idx] += wild1_combos
            fg_total_spins += 1
            remaining_spins -= 1
            
            # 检查是否retrigger
            c1_count = count_c1(final_board)
            if c1_count >= 3:
                remaining_spins += 5
        
        wins[fg_idx] = fg_total_win
        spins[fg_idx] = fg_total_spins
    
    return wins, spins, cascades_matrix, wild1_combos_matrix


def superfreegame_parallel(n, cascade_multipliers=None, game_set=None, verbose=True, num_workers=None, c=1, _force_multiprocess=False):
    """
    执行 n 次 Super Free Game 模拟（多进程并行版本）
    
    自动检测运行环境：
    - 在 Interactive 环境中且 num_workers > 1 时，使用 subprocess 方法
    - 在普通脚本中或 num_workers == 1 时，使用标准 multiprocessing
    
    参数:
        n: 执行次数
        cascade_multipliers: 消除倍数 [4] - [第0次, 第1次, 第2次, 第3+次]，预设 [2,4,6,10]
        game_set: 指定使用哪一套资料 (1-6)，None 则每次spin根据 Superwheel 随机选择
        verbose: 是否显示统计资讯
        num_workers: 使用的进程数，None 表示使用 CPU 核心数
        c: 分批次数，用于避免大规模模拟时的内存问题（默认为1，不分批）
        _force_multiprocess: 内部参数，强制使用 multiprocessing
    
    返回:
        wins: numpy array [n] - 每场的总得分
        spins: numpy array [n] - 每场的总spin次数
        cascades_matrix: numpy array [n][50] - 每场每次spin的消除数
    """
    if num_workers is None:
        num_workers = cpu_count()
    
    # 预设消除倍数
    if cascade_multipliers is None:
        cascade_multipliers = np.array([2, 4, 6, 10], dtype=np.int32)
    else:
        cascade_multipliers = np.array(cascade_multipliers, dtype=np.int32)
    
    # 如果 c > 1，则分批运行
    if c > 1:
        batch_size = n // c
        remaining = n % c
        
        all_wins = []
        all_spins = []
        all_cascades = []
        
        if verbose:
            print(f"分批运行: 共 {n:,} 次模拟，分为 {c} 批")
            overall_start_time = time.time()
        
        for i in range(c):
            current_batch = batch_size + (1 if i < remaining else 0)
            if verbose:
                print(f"\n=== 批次 {i+1}/{c}: {current_batch:,} 次模拟 ===")
            
            # 递归调用，但 c=1 避免无限递归
            wins, spins, cascades = \
                superfreegame_parallel(current_batch, cascade_multipliers=cascade_multipliers, 
                                     game_set=game_set, verbose=verbose, num_workers=num_workers, 
                                     c=1, _force_multiprocess=_force_multiprocess)
            
            all_wins.append(wins)
            all_spins.append(spins)
            all_cascades.append(cascades)
        
        # 合并所有批次的结果
        final_wins = np.concatenate(all_wins)
        final_spins = np.concatenate(all_spins)
        final_cascades = np.vstack(all_cascades)
        
        if verbose:
            overall_end_time = time.time()
            overall_elapsed = overall_end_time - overall_start_time
            print(f"\n{'='*60}")
            print(f"所有批次完成！")
            print(f"总模拟次数: {n:,}")
            print(f"总耗时: {overall_elapsed:.2f}秒")
            print(f"每秒模拟次数: {n/overall_elapsed:,.0f}")
            print(f"总得分: {np.sum(final_wins):,}")
            print(f"平均得分: {np.mean(final_wins):.2f}")
            print(f"最高得分: {np.max(final_wins):,}")
            print(f"最低得分: {np.min(final_wins):,}")
            print(f"平均spin次数: {np.mean(final_spins):.2f}")
            print(f"{'='*60}")
        
        return final_wins, final_spins, final_cascades
    
    # 在 Interactive 环境中且需要多进程时，使用 subprocess 方法
    if not _force_multiprocess and _is_interactive() and num_workers > 1:
        return _run_via_subprocess('superfreegame', {
            'n': n,
            'cascade_multipliers': cascade_multipliers.tolist() if isinstance(cascade_multipliers, np.ndarray) else cascade_multipliers,
            'game_set': game_set,
            'verbose': verbose,
            'num_workers': num_workers
        })
    
    data = _get_game_data()
    linkpoint = data['linkpoint']
    
    # 准备参数
    if game_set is not None:
        symbols = data[f'SuperFreeGameSymbol{game_set}']
        weights = data[f'SuperFreeGameSymbolWeight{game_set}']
        my_weights = data[f'SuperFreeGameMY{game_set}']
        ex_weights = data[f'SuperFreeGameEX{game_set}']
        
        drop_weights_list = np.zeros((4, 5, 34), dtype=np.int32)
        for i in range(4):
            drop_weights_list[i] = data[f'SuperFreeGameDrop{game_set}_{i+1}']
        
        all_symbols = np.zeros((6, 5, 150), dtype=np.int32)
        all_weights = np.zeros((6, 5, 150), dtype=np.int32)
        all_drop_weights_list = np.zeros((6, 4, 5, 34), dtype=np.int32)
        all_my_weights = np.zeros((6, 8), dtype=np.int32)
        all_ex_weights = np.zeros((6, 5, 5), dtype=np.int32)
        
        all_symbols[game_set-1] = symbols
        all_weights[game_set-1] = weights
        all_drop_weights_list[game_set-1] = drop_weights_list
        all_my_weights[game_set-1] = my_weights
        all_ex_weights[game_set-1] = ex_weights
        
        superwheel = np.zeros(6, dtype=np.int32)
        superwheel[game_set-1] = 1
        
        if verbose:
            print(f"执行 {n:,} 次 Super Free Game 模拟 (资料集 {game_set}) - 使用 {num_workers} 个进程")
    else:
        all_symbols = np.zeros((6, 5, 150), dtype=np.int32)
        all_weights = np.zeros((6, 5, 150), dtype=np.int32)
        all_drop_weights_list = np.zeros((6, 4, 5, 34), dtype=np.int32)
        all_my_weights = np.zeros((6, 8), dtype=np.int32)
        all_ex_weights = np.zeros((6, 5, 5), dtype=np.int32)
        
        for game_idx in range(6):
            game_num = game_idx + 1
            all_symbols[game_idx] = data[f'SuperFreeGameSymbol{game_num}']
            all_weights[game_idx] = data[f'SuperFreeGameSymbolWeight{game_num}']
            all_my_weights[game_idx] = data[f'SuperFreeGameMY{game_num}']
            all_ex_weights[game_idx] = data[f'SuperFreeGameEX{game_num}']
            
            for i in range(4):
                all_drop_weights_list[game_idx][i] = data[f'SuperFreeGameDrop{game_num}_{i+1}']
        
        superwheel = data['Superwheel']
        
        if verbose:
            print(f"执行 {n:,} 次 Super Free Game 模拟 (每次spin根据Superwheel抽选) - 使用 {num_workers} 个进程")
    
    if verbose:
        start_time = time.time()
    
    # 如果只使用1个进程，直接调用单进程版本（避免multiprocessing问题）
    if num_workers == 1:
        if verbose:
            print("  （使用单进程模式）")
        wins, spins, cascades_matrix = \
            _run_superfreegame_batch(n, superwheel, all_symbols, all_weights,
                                    all_drop_weights_list, linkpoint, all_my_weights,
                                    all_ex_weights, cascade_multipliers)
    else:
        # 多进程模式
        # 分割任务
        batch_size = max(1, n // num_workers)
        batches = []
        remaining = n
        
        for i in range(num_workers):
            if i == num_workers - 1:
                batch_n = remaining
            else:
                batch_n = batch_size
                remaining -= batch_n
            
            if batch_n > 0:
                batches.append(batch_n)
        
        # 创建进程池并执行
        worker_func = partial(
            _run_superfreegame_batch,
            superwheel=superwheel,
            all_symbols=all_symbols,
            all_weights=all_weights,
            all_drop_weights_list=all_drop_weights_list,
            linkpoint=linkpoint,
            all_my_weights=all_my_weights,
            all_ex_weights=all_ex_weights,
            cascade_multipliers=cascade_multipliers
        )
        
        with Pool(processes=num_workers) as pool:
            results = pool.map(worker_func, batches)
        
        # 合并结果
        wins = np.concatenate([r[0] for r in results])
        spins = np.concatenate([r[1] for r in results])
        cascades_matrix = np.vstack([r[2] for r in results])
    
    if verbose:
        end_time = time.time()
        elapsed = end_time - start_time
        print(f"模拟完成，耗时: {elapsed:.2f}秒")
        print(f"每秒模拟次数: {n/elapsed:,.2f}")
        print(f"总得分: {np.sum(wins):,}")
        print(f"平均得分: {np.mean(wins):.2f}")
        print(f"最高得分: {np.max(wins):,}")
        print(f"最低得分: {np.min(wins):,}")
        print(f"平均spin次数: {np.mean(spins):.2f}")
        print(f"最多spin次数: {np.max(spins)}")
        print(f"最少spin次数: {np.min(spins)}")
    
    return wins, spins, cascades_matrix


def _run_superfreegame_batch(batch_n, superwheel, all_symbols, all_weights,
                              all_drop_weights_list, linkpoint, all_my_weights,
                              all_ex_weights, cascade_multipliers):
    """
    在单个进程中执行一批super free game模拟
    
    返回: (wins, spins, cascades_matrix)
    """
    wins = np.zeros(batch_n, dtype=np.int32)
    spins = np.zeros(batch_n, dtype=np.int32)
    cascades_matrix = np.full((batch_n, 50), -1, dtype=np.int32)
    
    for fg_idx in range(batch_n):
        remaining_spins = 10
        fg_total_spins = 0
        fg_total_win = 0
        
        while remaining_spins > 0 and fg_total_spins < 50:
            game_set_idx = weighted_choice(superwheel)
            
            symbols = all_symbols[game_set_idx]
            weights = all_weights[game_set_idx]
            drop_weights_list = all_drop_weights_list[game_set_idx]
            my_weights = all_my_weights[game_set_idx]
            ex_weights = all_ex_weights[game_set_idx]
            
            win, cascade, final_board, _ = play_one_spin_freegame(
                symbols, weights, drop_weights_list,
                linkpoint, my_weights, ex_weights, cascade_multipliers
            )
            
            fg_total_win += win
            cascades_matrix[fg_idx, fg_total_spins] = cascade
            fg_total_spins += 1
            remaining_spins -= 1
            
            c1_count = count_c1(final_board)
            if c1_count >= 3:
                remaining_spins += 5
        
        wins[fg_idx] = fg_total_win
        spins[fg_idx] = fg_total_spins
    
    return wins, spins, cascades_matrix


# ============================================================================
# 性能对比和测试函数
# ============================================================================

def benchmark_comparison(n=100000, game_set=1):
    """
    对比单线程版本和多进程版本的性能
    注意：需要安装原始 simulation.py 才能运行此对比
    
    参数:
        n: 测试次数
        game_set: 使用的资料集
    """
    try:
        from simulation import basegame, freegame
    except ImportError:
        print("无法导入 simulation.py，跳过性能对比")
        return
    
    print("=" * 60)
    print(f"性能对比测试 (n={n:,}, game_set={game_set})")
    print("=" * 60)
    
    # 测试 basegame
    print("\n--- Base Game ---")
    print("单线程版本:")
    start = time.time()
    basegame(n, game_set=game_set, verbose=False)
    single_time = time.time() - start
    print(f"耗时: {single_time:.2f}秒, 速度: {n/single_time:,.0f} spins/秒")
    
    print("\n多进程版本:")
    start = time.time()
    basegame_parallel(n, game_set=game_set, verbose=False)
    parallel_time = time.time() - start
    print(f"耗时: {parallel_time:.2f}秒, 速度: {n/parallel_time:,.0f} spins/秒")
    
    speedup = single_time / parallel_time
    print(f"\n加速比: {speedup:.2f}x")
    
    # 测试 freegame
    print("\n" + "=" * 60)
    print("--- Free Game ---")
    print("单线程版本:")
    start = time.time()
    freegame(n//10, game_set=game_set, verbose=False)
    single_time = time.time() - start
    print(f"耗时: {single_time:.2f}秒, 速度: {(n//10)/single_time:,.0f} games/秒")
    
    print("\n多进程版本:")
    start = time.time()
    freegame_parallel(n//10, game_set=game_set, verbose=False)
    parallel_time = time.time() - start
    print(f"耗时: {parallel_time:.2f}秒, 速度: {(n//10)/parallel_time:,.0f} games/秒")
    
    speedup = single_time / parallel_time
    print(f"\n加速比: {speedup:.2f}x")
    print("=" * 60)




# %%
import numpy as np

b1 = np.array([-1,0,1,2,3,4,5,6,7,8,9,10,15,20,25,30,35,40,45,50,60,70,80,90,100,120,140])

b2 = np.array([3,0.9,0.9,0.9,0.9,0.9,0.919,0.9,0.7,0.6,0.6,0.332,
               0,0,0,0,0,0,0,0,0,0,0,0,0,0.000001,0,0.6])
b3 = np.array([1.8,0.664,0.605,0.486,0.3,0.3,0.15,0.12,0.15,0.12,0.11,0.148,0.1,0.1,0.093,0.05,0.06,0.07,0.08,0.04,0.043,0.051,0.063,0.058,0.01,0.004,0.5])
b4 = np.array([1.33,0.7,0.45,0.4,0.3,0.1,0.1,0.07,0.08,0.25,0.25,0.125,0.028,0.03,0.02,0.03,0.182,0.05,0.04,0.104,0.001,0.001,0.001,0.001,0.001,0.001,0.5])

a = list(a)

x = a[0] / 100

idx = np.searchsorted(b1[1:], x, side='left')

new_a7 = np.where(
    a[1] >= 3,
    b2[-1],
    b2[:len(b1)][idx]
)

a.append(new_a7)

a = tuple(a)

# %%
import numpy as np

d1 = np.array([-1,0,1,2,3,4,5,6,7,8,9,10,15,20,25,30,35,40,45,50,60,70,80,90,100,120,140,160,180,200,250,300,350,400,450,500,550,600,650,700,750,800,850,900,950,1000,2000,3000,4000
])

d2 = np.array([0,0,0,0,0,0,0,0,0.2,0.2,0.2,0.08,0.08,0.08,0.08,0.08,0.08,0.08,0.08,0.03,0.022,0.02,0.018,0.02,0.023,0.015,0.015,0.013,0.01,0.007,0.004,0.004,0.004,0.004,0.004,0.004,0.004,0.004,0.003,0.003,0.003,0.003,0.003,0.003,0.003,0.0008,0.0008,0,0
])
d3 = np.array([0,0,0,0,0,0,0,0,0,0,0,0,0,3,1,1,5,1,1,2,0.2,0.2,1,1.1,0.1,0.1,0.1,0.2,0.2,0.3,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0,0,0
])
d4 = np.array([0,0,0,0,0,0,0,0,0,0,0,1.362,1,1,1,1,1,1,1,1.10259775626804,0.852717318195244,1,1,1,0.9054,0.4,0.3,0.205,0.121680943090726,0.15,0.0616612453196663,0.2,0.0309739324280626,0.08,0.0179053746386122,0.04,0.01,0.02,0.02,0.02,0.02,0.02,0.02,0.02,0.02,0.02,0.02,0.01,0
])
d5 = np.array([0,0,0,0,0,0,0,0,0,0,0,0,0,3.67,1.2,3.3,1,1,1,1.5,0.5,0.5,0.5,0.8,0.8,0.4,0.4,0.8065,0.5,0.248,0.12,0.12,0.08,0.07,0.07,0.04,0.029,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01,0.01
])
f = list(f)

x = f[0] / 100

idx = np.searchsorted(d1[1:], x, side='left')

new_f7_d2 = d2[idx]
new_f7_d3 = d3[idx]
new_f7_d4 = d4[idx]
new_f7_d5 = d5[idx]

f.append(new_f7_d2)
f.append(new_f7_d3)
f.append(new_f7_d4)
f.append(new_f7_d5)

f = tuple(f)
# %%
