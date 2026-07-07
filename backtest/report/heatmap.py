"""
参数热力图：可视化双参数交叉的收益分布
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np
from pathlib import Path


def plot_param_heatmap(results_df: pd.DataFrame,
                        x_param: str = None,
                        y_param: str = None,
                        metric: str = 'total_return_pct',
                        title: str = None,
                        save_path: str = None) -> str:
    """
    参数热力图

    自动检测 DataFrame 中的参数列并生成热力图
    如果只有2个参数维度，生成 2D 热力图
    如果更多维度，选择最重要的2个或生成 multiple subplots
    """
    # 从 buy_params / sell_params 字符串中提取参数值
    df = _extract_param_columns(results_df)

    if df.empty:
        return ""

    param_cols = [c for c in df.columns if c.startswith('param_')]
    if len(param_cols) < 2:
        return "参数维度不足，无法生成热力图"

    # 如果用户指定了参数列名，优先使用
    if x_param and y_param:
        x_col = x_param
        y_col = y_param
    else:
        # 选择前2个变化最多的参数
        variances = {c: df[c].nunique() for c in param_cols}
        sorted_params = sorted(variances.items(), key=lambda x: x[1], reverse=True)
        x_col = sorted_params[0][0]
        y_col = sorted_params[1][0] if len(sorted_params) > 1 else sorted_params[0][0]

    # 创建透视表
    pivot = df.pivot_table(
        values=metric,
        index=y_col,
        columns=x_col,
        aggfunc='mean'
    )

    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(pivot, annot=True, fmt='.1f', cmap='RdYlGn',
                center=0, ax=ax, cbar_kws={'label': f'{metric}'})

    ax.set_title(title or f'参数热力图: {metric}', fontsize=14, fontweight='bold')
    ax.set_xlabel(x_col)
    ax.set_ylabel(y_col)

    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close()
        return save_path
    else:
        tmp_path = Path(__file__).parent.parent.parent / 'heatmap_temp.png'
        plt.savefig(str(tmp_path), dpi=150, bbox_inches='tight')
        plt.close()
        return str(tmp_path)


def _extract_param_columns(df: pd.DataFrame) -> pd.DataFrame:
    """从 buy_params / sell_params 字符串列中提取单独的参数字段"""
    df = df.copy()

    # 解析 buy_params 字符串 (格式: "{'key': value, ...}")
    if 'buy_params' in df.columns:
        buy_params_expanded = _parse_dict_column(df['buy_params'], prefix='param_buy_')
        for col in buy_params_expanded.columns:
            df[col] = buy_params_expanded[col]

    if 'sell_params' in df.columns:
        sell_params_expanded = _parse_dict_column(df['sell_params'], prefix='param_sell_')
        for col in sell_params_expanded.columns:
            df[col] = sell_params_expanded[col]

    return df


def _parse_dict_column(series: pd.Series, prefix: str = 'param_') -> pd.DataFrame:
    """将字符串字典列解析为单独的 DataFrame 列"""
    import ast
    result = {}

    for idx, val in series.items():
        if isinstance(val, str):
            try:
                d = ast.literal_eval(val)
            except (ValueError, SyntaxError):
                d = {}
        elif isinstance(val, dict):
            d = val
        else:
            d = {}

        for k, v in d.items():
            col_name = f'{prefix}{k}'
            if col_name not in result:
                result[col_name] = {}
            result[col_name][idx] = v

    return pd.DataFrame(result)


def plot_metric_distribution(results_df: pd.DataFrame,
                               metric: str = 'total_return_pct',
                               title: str = None,
                               save_path: str = None) -> str:
    """
    指标分布直方图：展示所有参数组合的收益分布
    """
    fig, ax = plt.subplots(figsize=(10, 6))

    values = results_df[metric].dropna()

    if values.empty:
        return ""

    ax.hist(values, bins=30, color='#3498db', alpha=0.7, edgecolor='white')
    ax.axvline(x=values.mean(), color='red', linestyle='--', label=f'均值: {values.mean():.2f}')
    ax.axvline(x=values.median(), color='orange', linestyle='--', label=f'中位数: {values.median():.2f}')
    ax.axvline(x=0, color='gray', linewidth=1)

    ax.set_xlabel(metric)
    ax.set_ylabel('频次')
    ax.set_title(title or f'{metric} 分布')
    ax.legend()

    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close()
        return save_path
    else:
        tmp_path = Path(__file__).parent.parent.parent / 'dist_temp.png'
        plt.savefig(str(tmp_path), dpi=150, bbox_inches='tight')
        plt.close()
        return str(tmp_path)
