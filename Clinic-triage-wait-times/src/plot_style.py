import matplotlib.pyplot as plt

PALETTE = {"primary": "#0F4C5C", "accent": "#E36414", "grey": "#8C8C8C", "good": "#2E8B57", "bad": "#C0392B",
           "light": "#CFE3E8", "gold": "#C9A227"}


def setup():
    plt.rcParams.update({
        "figure.dpi": 130, "savefig.dpi": 160, "savefig.bbox": "tight",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.alpha": 0.25, "axes.titleweight": "bold",
        "axes.titlesize": 12, "font.size": 10,
        "axes.prop_cycle": plt.cycler(color=[PALETTE["primary"], PALETTE["accent"], PALETTE["good"], PALETTE["grey"], PALETTE["bad"]]),
    })
