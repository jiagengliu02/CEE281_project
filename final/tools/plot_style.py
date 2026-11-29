"""Shared figure style for the report figures (English labels, one palette)."""
TEXT, MUTED, GRID = '#0b0b0b', '#52514e', '#e4e3df'

# Signal controllers: baselines in grey, responsive controllers in colour.
CONTROLLER_COLOR = {'fixed': '#52514e', 'fixed_hindsight': '#9a9893', 'actuated': '#e87ba4',
                    'adaptive': '#eb6834', 'adaptive_no_forecast': '#eb6834', 'adaptive_full': '#eb6834',
                    'exhaustive': '#1baf7a', 'spillback_guard': '#2a78d6', 'spillback_guard_zone': '#eda100'}
CONTROLLER_LABEL = {'fixed': 'Fixed (Webster)', 'fixed_hindsight': 'Fixed, surge-timed', 'actuated': 'Actuated',
                    'adaptive': 'Pressure + forecast', 'adaptive_no_forecast': 'Pressure, no forecast',
                    'adaptive_full': 'Pressure, whole approach', 'exhaustive': 'Exhaustive service',
                    'spillback_guard': 'Spillback guard', 'spillback_guard_zone': 'Guard, zone only'}
CONTROLLER_STYLE = {'fixed_hindsight': '--', 'adaptive_no_forecast': ':', 'adaptive_full': '--'}


def pyplot():
    """matplotlib.pyplot with the report style, or None when matplotlib is missing."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('matplotlib not installed: figures skipped (tables are complete).')
        return None
    plt.rcParams.update({'axes.edgecolor': MUTED, 'axes.labelcolor': TEXT, 'xtick.color': MUTED,
                         'ytick.color': MUTED, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6,
                         'axes.axisbelow': True, 'figure.dpi': 150, 'legend.frameon': False,
                         'font.size': 9, 'axes.titlesize': 9.5})
    return plt
