"""
SocialIQ Analytics Bridge Script
Reads JSON array of post records from stdin, processes through analytics engine,
and returns clean JSON structure matching Stitch UI specifications.
"""

import sys
import json
import math
from typing import List, Dict, Any
import pandas as pd
import numpy as np

from preprocessing import prepare_dataset
from insights import generate_insights
from analytics import (
    calculate_overview_kpis,
    calculate_descriptive_statistics,
    calculate_content_type_analysis,
    calculate_category_analysis,
    calculate_platform_analysis,
    calculate_day_of_week_analysis,
    calculate_posting_hour_analysis,
    calculate_time_heatmap,
    calculate_correlation_analysis,
    get_top_performing_posts,
    calculate_performance_score,
    sanitize_value,
    DAYS_ORDERED
)

def format_number(num: float, is_percent: bool = False) -> str:
    """Formats large numbers nicely (e.g. 1.2M, 45.2K, 6.8%)."""
    if num is None or math.isnan(num) or math.isinf(num):
        return "0%" if is_percent else "0"
    
    if is_percent:
        return f"{round(float(num), 2)}%"
    
    n = float(num)
    abs_n = abs(n)
    if abs_n >= 1_000_000:
        val = round(n / 1_000_000, 1)
        return f"{val:.1f}M" if val % 1 != 0 else f"{int(val)}M"
    if abs_n >= 1_000:
        val = round(n / 1_000, 1)
        return f"{val:.1f}K" if val % 1 != 0 else f"{int(val)}K"
    return f"{int(round(n)):,}"

def compute_time_series(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Generates daily aggregated time series for Performance Overview AreaChart."""
    if df.empty or 'date' not in df.columns:
        return []
    
    df_copy = df.copy()
    df_copy['date_parsed'] = pd.to_datetime(df_copy['date'], errors='coerce')
    df_copy = df_copy.dropna(subset=['date_parsed'])
    if df_copy.empty:
        return []
    
    df_copy['date_day'] = df_copy['date_parsed'].dt.strftime('%Y-%m-%d')
    df_copy['date_display'] = df_copy['date_parsed'].dt.strftime('%b %-d')
    
    grouped = df_copy.groupby(['date_day', 'date_display']).agg(
        views=('views', 'sum'),
        reach=('reach', 'sum'),
        engagement_rate=('engagement_rate', 'mean')
    ).reset_index()
    
    grouped = grouped.sort_values(by='date_day')
    
    results = []
    for _, row in grouped.iterrows():
        results.append({
            'date': str(row['date_display']),
            'full_date': str(row['date_day']),
            'views': int(row['views']),
            'reach': int(row['reach']),
            'engagement': sanitize_value(round(float(row['engagement_rate']), 2))
        })
    return results

def compute_format_performance(content_analysis: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Formats format performance cards with progress bars for Dashboard."""
    if not content_analysis:
        return []
    
    max_views = max([c.get('average_views', 0) for c in content_analysis], default=1)
    if max_views <= 0:
        max_views = 1
    
    color_palette = [
        {'color': 'bg-primary', 'textColor': 'text-primary'},
        {'color': 'bg-secondary', 'textColor': 'text-secondary'},
        {'color': 'bg-text-secondary', 'textColor': 'text-text-secondary'},
        {'color': 'bg-outline', 'textColor': 'text-text-muted'},
    ]
    
    results = []
    for idx, c in enumerate(content_analysis):
        style = color_palette[idx % len(color_palette)]
        avg_views = c.get('average_views', 0)
        pct = max(10, min(100, int(round((avg_views / max_views) * 100)))) if avg_views > 0 else 0
        
        results.append({
            'format': c.get('content_type', 'Unknown'),
            'avgViews': f"{format_number(avg_views)} avg",
            'percentage': pct,
            'color': style['color'],
            'textColor': style['textColor'],
            'postCount': c.get('post_count', 0)
        })
    return results

def compute_quick_insights(df: pd.DataFrame, limit: int = 3) -> List[Dict[str, Any]]:
    """
    Dashboard quick insights, taken from the rule-based insights engine (insights.py)
    so the Dashboard and Insights page always agree and share its sample-size guards.
    Prefers clear findings (strengths / warnings) over neutral "no clear leader" ones.
    """
    result = generate_insights(df)
    if result['status'] != 'ok':
        return []

    styles = {
        'positive': ('text-success', 'bg-success'),
        'warning': ('text-warning', 'bg-warning'),
        'neutral': ('text-secondary', 'bg-secondary'),
    }
    ranked = sorted(result['insights'], key=lambda i: i['severity'] == 'neutral')  # stable sort
    quick = []
    for insight in ranked[:limit]:
        tag_color, dot_color = styles.get(insight['severity'], styles['neutral'])
        quick.append({
            'tag': insight['category'],
            'tagColor': tag_color,
            'dotColor': dot_color,
            'text': f"{insight['title']}: {insight['value']} {insight['metric'].lower()}.",
            'highlight': insight['value'],
        })
    return quick

def compute_heatmap_7x7(df: pd.DataFrame) -> List[List[int]]:
    """
    Computes a 7 (days) x 7 (hour windows) density matrix of mean engagement rate.
    Columns are 3-hour windows starting at 6am, 9am, 12pm, 3pm, 6pm, 9pm, plus a
    12am column covering midnight–6am, so every posting hour falls in exactly one cell.
    Values 0 (low/no posts) to 3 (peak).
    """
    hour_windows = [range(6, 9), range(9, 12), range(12, 15), range(15, 18), range(18, 21), range(21, 24), range(0, 6)]
    full_days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

    if df.empty or 'day_of_week' not in df.columns or 'posting_hour' not in df.columns:
        return [[0]*7 for _ in range(7)]

    # Extract mean engagement rate per day × hour window
    values = []
    raw_matrix = []
    for full_day in full_days:
        day_rows = df[df['day_of_week'] == full_day]
        row = []
        for window in hour_windows:
            cell = day_rows[day_rows['posting_hour'].isin(list(window))]['engagement_rate']
            val = float(cell.mean()) if len(cell) else 0.0
            row.append(val)
            if val > 0:
                values.append(val)
        raw_matrix.append(row)
        
    if not values:
        return [[0]*7 for _ in range(7)]
        
    q1 = float(np.percentile(values, 25))
    q2 = float(np.percentile(values, 60))
    q3 = float(np.percentile(values, 85))
    
    matrix = []
    for r in raw_matrix:
        row = []
        for v in r:
            if v <= 0:
                row.append(0)
            elif v >= q3:
                row.append(3)
            elif v >= q2:
                row.append(2)
            elif v >= q1:
                row.append(1)
            else:
                row.append(0)
        matrix.append(row)
    return matrix

def compute_formatted_top_posts(df: pd.DataFrame, limit: int = 5) -> List[Dict[str, Any]]:
    """Formats top posts matching Stitch UI cards."""
    if df.empty:
        return []
    
    posts = get_top_performing_posts(df, limit=limit, sort_by='views')
    formatted = []
    icon_map = {
        'Reel': ('play_circle', 'text-primary'),
        'Carousel': ('view_carousel', 'text-secondary'),
        'Video': ('videocam', 'text-text-secondary'),
        'Image': ('image', 'text-text-muted'),
        'Text': ('article', 'text-text-muted')
    }
    
    for p in posts:
        c_type = p.get('content_type', 'Reel')
        icon, icon_color = icon_map.get(c_type, ('play_circle', 'text-primary'))
        post_id = p.get('post_id', 'P000')
        title = f"{p.get('category', 'Post')} — {c_type} ({post_id})"
        
        formatted.append({
            'id': post_id,
            'title': title,
            'type': c_type,
            'category': p.get('category', 'General'),
            'views': format_number(p.get('views', 0)),
            'er': f"{p.get('engagement_rate', 0)}%",
            'tier': p.get('tier', 'Medium'),
            'icon': icon,
            'iconColor': icon_color,
            'score': p.get('performance_score', 50)
        })
    return formatted

def compute_formatted_correlation(corr_res: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Formats correlation matrix rows matching Stitch Analytics table."""
    table = corr_res.get('table', [])
    if not table:
        return []
    
    # Mapping for Stitch column names: views, likes, comments, shares, saves, reach, er
    formatted = []
    display_names = {
        'views': 'Views',
        'likes': 'Likes',
        'comments': 'Comments',
        'shares': 'Shares',
        'saves': 'Saves',
        'reach': 'Reach',
        'engagement_rate': 'Eng. Rate'
    }
    
    for row in table:
        m = row.get('metric', '')
        formatted.append({
            'metric': display_names.get(m, m.title()),
            'views': f"{row.get('views', 0.0):.2f}",
            'likes': f"{row.get('likes', 0.0):.2f}",
            'comments': f"{row.get('comments', 0.0):.2f}",
            'shares': f"{row.get('shares', 0.0):.2f}",
            'saves': f"{row.get('saves', 0.0):.2f}",
            'reach': f"{row.get('reach', 0.0):.2f}",
            'er': f"{row.get('engagement_rate', 0.0):.2f}",
        })
    return formatted

def compute_formatted_day_analysis(day_res: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Formats day of week volume cards with percentage heights for Stitch."""
    if not day_res:
        return []
    
    max_count = max([d.get('post_count', 0) for d in day_res], default=1)
    if max_count <= 0:
        max_count = 1
        
    formatted = []
    for d in day_res:
        count = d.get('post_count', 0)
        # Days with no posts get no bar; others keep a 10% minimum so small counts stay visible
        pct = max(10, min(100, int(round((count / max_count) * 100)))) if count > 0 else 0
        formatted.append({
            'day': d.get('day_short', d.get('day', '')[:3]),
            'fullDay': d.get('day', ''),
            'count': count,
            'height': f"{pct}%",
            'isPeak': bool(count == max_count and count > 0)
        })
    return formatted

def compute_formatted_content_analysis(content_res: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Formats content analysis rows with width percentages."""
    if not content_res:
        return []
    
    max_eng = max([c.get('average_engagement_rate', 0) for c in content_res], default=1)
    if max_eng <= 0:
        max_eng = 1
        
    formatted = []
    for c in content_res:
        eng = c.get('average_engagement_rate', 0)
        # A zero value gets no bar instead of a misleading 10% one
        width_pct = max(10, min(100, int(round((eng / max_eng) * 100)))) if eng > 0 else 0
        formatted.append({
            'format': c.get('content_type', 'Unknown'),
            'avgEng': f"{eng}%",
            'count': c.get('post_count', 0),
            'width': f"{width_pct}%"
        })
    return formatted

def compute_formatted_category_analysis(cat_res: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Formats category analysis rows with width percentages."""
    if not cat_res:
        return []
    
    max_views = max([c.get('average_views', 0) for c in cat_res], default=1)
    if max_views <= 0:
        max_views = 1
        
    formatted = []
    for c in cat_res:
        views = c.get('average_views', 0)
        width_pct = max(10, min(100, int(round((views / max_views) * 100)))) if views > 0 else 0
        formatted.append({
            'category': c.get('category', 'Unknown'),
            'avgViews': format_number(views),
            'eng': f"{c.get('average_engagement_rate', 0)}%",
            'width': f"{width_pct}%"
        })
    return formatted

def compute_formatted_descriptive_stats(stats_res: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Formats descriptive statistics table rows with commas and precision."""
    formatted = []
    for row in stats_res:
        m = row.get('metric', '')
        is_er = (m == 'Engagement Rate')
        formatted.append({
            'metric': 'Eng. Rate' if is_er else m,
            'mean': f"{row.get('mean', 0):,.1f}%" if is_er else f"{row.get('mean', 0):,.1f}",
            'median': f"{row.get('median', 0):,.1f}%" if is_er else f"{row.get('median', 0):,.1f}",
            'std': f"{row.get('std_dev', 0):,.1f}%" if is_er else f"{row.get('std_dev', 0):,.1f}",
            'min': f"{row.get('min', 0):,.1f}%" if is_er else f"{row.get('min', 0):,.0f}",
            'max': f"{row.get('max', 0):,.1f}%" if is_er else f"{row.get('max', 0):,.0f}",
        })
    return formatted

def build_dashboard_payload(data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Full analytics payload for GET /api/analytics. Used both by the stdin CLI below
    and in-process by the Flask service (app.py), which avoids a Python start-up per request.
    """
    if not isinstance(data, list) or len(data) == 0:
        empty_res = {
            'totalPosts': 0,
            'isEmpty': True,
            'kpis': {
                'total_posts': 0,
                'total_views': 0,
                'total_likes': 0,
                'average_engagement_rate': 0.0,
                'total_reach': 0,
                'total_comments': 0,
                'total_shares': 0,
                'total_saves': 0,
                'average_views': 0.0
            },
            'overviewKpiCards': [
                {'label': 'TOTAL POSTS', 'value': '0', 'delta': '0.0%', 'icon': 'layers', 'isPositive': True},
                {'label': 'TOTAL VIEWS', 'value': '0', 'delta': '0.0%', 'icon': 'visibility', 'isPositive': True},
                {'label': 'TOTAL LIKES', 'value': '0', 'delta': '0.0%', 'icon': 'favorite', 'isPositive': True},
                {'label': 'ENGAGEMENT RATE', 'value': '0.0%', 'delta': '0.0%', 'icon': 'bolt', 'isPositive': True},
            ],
            'timeSeries': [],
            'formatPerformance': [],
            'topPosts': [],
            'quickInsights': [],
            'descriptiveStats': [],
            'contentAnalysis': [],
            'categoryAnalysis': [],
            'platformAnalysis': [],
            'dayAnalysis': [],
            'heatmapMatrix': [[0]*7 for _ in range(7)],
            'correlationMatrix': [],
        }
        return empty_res

    # Process through pipeline
    df = prepare_dataset(data)

    overview_kpis = calculate_overview_kpis(df)
    descriptive_stats = calculate_descriptive_statistics(df)
    content_analysis = calculate_content_type_analysis(df)
    category_analysis = calculate_category_analysis(df)
    platform_analysis = calculate_platform_analysis(df)
    day_analysis = calculate_day_of_week_analysis(df)
    hour_analysis = calculate_posting_hour_analysis(df)
    correlation_analysis = calculate_correlation_analysis(df)
    time_series = compute_time_series(df)
    format_performance = compute_format_performance(content_analysis)
    quick_insights = compute_quick_insights(df)
    heatmap_7x7 = compute_heatmap_7x7(df)
    formatted_top_posts = compute_formatted_top_posts(df, limit=5)
    formatted_corr = compute_formatted_correlation(correlation_analysis)
    formatted_days = compute_formatted_day_analysis(day_analysis)
    formatted_content = compute_formatted_content_analysis(content_analysis)
    formatted_category = compute_formatted_category_analysis(category_analysis)
    formatted_stats = compute_formatted_descriptive_stats(descriptive_stats)

    total_posts = overview_kpis['total_posts']
    total_views = overview_kpis['total_views']
    total_reach = overview_kpis['total_reach']
    er = overview_kpis['average_engagement_rate']

    # Average of the per-post performance score, benchmarked against this dataset
    scores = [calculate_performance_score(row, df)['score'] for _, row in df.iterrows()]
    avg_score = round(float(np.mean(scores)), 1) if scores else 0.0
    high_tier = sum(1 for s in scores if s >= 70)
    median_er = float(df['engagement_rate'].median()) if total_posts else 0.0
    platform_count = int(df['platform'].nunique())

    # Every value and caption below is computed from the user's data; no period-over-period
    # deltas are shown because the dashboard has no comparison period (see Compare page).
    kpi_cards = [
        {
            'label': 'TOTAL POSTS',
            'value': f"{total_posts:,}",
            'caption': f"across {platform_count} platform{'s' if platform_count != 1 else ''}",
            'icon': 'layers',
        },
        {
            'label': 'TOTAL VIEWS',
            'value': format_number(total_views),
            'caption': f"{format_number(overview_kpis['average_views'])} avg per post",
            'icon': 'visibility',
        },
        {
            'label': 'TOTAL REACH',
            'value': format_number(total_reach),
            'caption': f"{format_number(total_reach / total_posts if total_posts else 0)} avg per post",
            'icon': 'groups',
        },
        {
            'label': 'ENGAGEMENT RATE',
            'value': f"{er:.2f}%",
            'caption': f"median {median_er:.2f}%",
            'icon': 'bolt',
        },
        {
            'label': 'PERFORMANCE SCORE',
            'value': f"{avg_score:.1f}",
            'caption': f"{high_tier} high-tier post{'s' if high_tier != 1 else ''}",
            'icon': 'speed',
        },
    ]

    response_payload = {
        'totalPosts': total_posts,
        'isEmpty': False,
        'kpis': {**overview_kpis, 'average_performance_score': avg_score},
        'overviewKpiCards': kpi_cards,
        'timeSeries': time_series,
        'formatPerformance': format_performance,
        'topPosts': formatted_top_posts,
        'quickInsights': quick_insights,
        'descriptiveStats': formatted_stats,
        'contentAnalysis': formatted_content,
        'categoryAnalysis': formatted_category,
        'platformAnalysis': platform_analysis,
        'dayAnalysis': formatted_days,
        'heatmapMatrix': heatmap_7x7,
        'correlationMatrix': formatted_corr,
    }

    return response_payload


def main():
    try:
        raw_input = sys.stdin.read().strip()
        data = json.loads(raw_input) if raw_input else []
    except Exception as e:
        sys.stderr.write(f"Failed to parse input JSON: {str(e)}\n")
        data = []
    print(json.dumps(build_dashboard_payload(data)))

if __name__ == '__main__':
    main()
