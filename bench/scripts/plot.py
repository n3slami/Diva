# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import argparse
import json
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
import itertools, os
from pathlib import Path
import logging
from copy import deepcopy


rc_fonts = {
    "font.family": "serif",
    "font.size": 9.5,
    "text.usetex": True,
    'text.latex.preamble': r'\usepackage{mathpazo}'}
matplotlib.rcParams.update(rc_fonts)

logging.getLogger().setLevel(logging.INFO)

RANGE_FILTERS_STYLE_KWARGS = {"diva_int": {"marker": 'v', "color": "fuchsia", "zorder": 12, "label": "Diva (Int)", "linestyle": "--"},
                              "steroids_int": {"marker": 'v', "color": "fuchsia", "zorder": 12, "label": "Diva (Int)", "linestyle": "--"},
                              "diva": {"marker": 'v', "color": "fuchsia", "zorder": 12, "label": "Diva", "linestyle": ":"},
                              "steroids": {"marker": 'v', "color": "fuchsia", "zorder": 12, "label": "Diva", "linestyle": ":"},
                              "diva_compressed": {"marker": 'v', "color": "fuchsia", "zorder": 12, "label": "Diva (+ Order-Preserving Entropy Encoding)", "linestyle": "-."},
                              "diva_binary_trie": {"marker": 'v', "color": "fuchsia", "zorder": 12, "label": "Diva++"},
                              "diva_binary_trie_uncompressed": {"marker": 'v', "color": "fuchsia", "zorder": 12, "label": "Diva (+ Bit-Level Full Key Differentiation)", "linestyle": "--"},
                              "diva_binary_trie_no_adapt": {"marker": 'v', "color": "fuchsia", "zorder": 12, "label": "Diva++ (No Adaptations)", "linestyle": "-."},
                              "memento": {"marker": '4', "color": "C1", "zorder": 11, "label": "Memento"},
                              "memento_shorter_range": {"marker": '4', "color": "C1", "zorder": 11, "label": "Memento ($2^{7}$ Range)"},
                              "memento_longer_range": {"marker": '4', "color": "C1", "zorder": 11, "label": "\\textbf{Memento ($2^{10}$ Range)}", "linestyle": ":"},
                              "memento_expandable": {"marker": '4', "color": "C1", "zorder": 11, "label": "Memento"},
                              "grafite": {"marker": 'o', "color": "teal", "label": "Grafite"},
                              "base": {"marker": 'x', "color": "dimgray", "zorder": 10, "label": "Baseline"},
                              "snarf": {"marker": '^', "color": "black", "label": "SNARF"},
                              "oasis": {"marker": '+', "color": "darkkhaki", "label": "Oasis+"},
                              "surf": {"marker": 's', "color": "C2", "label": "SuRF"},
                              "surf_compressed": {"marker": 's', "color": "C2", "label": "SuRF (+ Order-Preserving Entropy Encoding)", "linestyle": "-."},
                              "proteus": {"marker": 'X', "color": "dimgray", "label": "Proteus"},
                              "proteus_mistuned": {"marker": 'X', "color": "dimgray", "label": "Proteus (Diff. Tune)", "linestyle": ":"},
                              "rosetta": {"marker": 'd', "color": "C4", "label": "Rosetta"},
                              "rosetta_shorter_range": {"marker": 'd', "color": "C4", "label": "Rosetta ($2^{7}$ Range)"},
                              "rosetta_longer_range": {"marker": 'd', "color": "C4", "label": "\\textbf{Rosetta ($2^{10}$ Range)}", "linestyle": ":"},
                              "rencoder": {"marker": '>', "color": "C5", "label": "REncoder"}}
RANGE_FILTERS_HATCHES = {"diva_int": '',
                         "diva": '...',
                         "diva_binary_trie": '|||',
                         "memento": '///',
                         "memento_expandable": '///',
                         "grafite": '\\\\\\',
                         "none": '|',
                         "snarf": '---',
                         "oasis": '++++',
                         "surf": 'xxx',
                         "proteus": 'o',
                         "rosetta": 'O',
                         "rencoder": '*'}
LINES_STYLE = {"markersize": 4, "linewidth": 0.7, "fillstyle": "none"}
DATASET_NAMES = {"unif": r"$\textsc{Uniform}$", 
                 "norm": r"$\textsc{Normal}$",
                 "corr": r"$\textsc{Correlated}$", 
                 "real": r"$\textsc{Real}$", 
                 "books": r"$\textsc{Books}$",
                 "osm": r"$\textsc{OSM}$",
                 "fb": r"$\textsc{FB}$",
                 "enwiki": r"$\textsc{EnWiki}$",
                 "emails": r"$\textsc{Emails}$",
                 "quotes": r"$\textsc{URLs}$"}
RANGE_LENGTH_NAMES = {"point": "Point",
                      "short": "Range ($R=2^{10}$)",
                      "long": "Range ($R=2^{20}$)"}
RANGE_LENGTH_TAGS = {"short": "$R=2^{10}$",
                     "long": "$R=2^{20}$"}


def fix_file_contents(contents):
    contents = contents[contents.find('{'):]
    contents = contents.replace("nan", "0")
    last_comma = -1
    commas_to_remove = []
    for i in range(len(contents)):
        if contents[i] == ',':
            last_comma = i
        elif contents[i] == '}':
            commas_to_remove.append(last_comma)
    for i in reversed(commas_to_remove):
        contents = contents[:i] + contents[i+1:]
    return contents


def plot_fpr(result_dir, output_dir, include_longer_range_tune=False):
    TITLE_FONT_SIZE = 9.5
    LEGEND_FONT_SIZE = 7
    YLABEL_FONT_SIZE = 9.5
    XLABEL_FONT_SIZE = 9.5
    XTICK_FONT_SIZE = 8
    WIDTH = 8
    HEIGHT = 5
    YTICKS_SMALL = [1, 1e-01, 1e-02, 1e-03]
    YTICKS = [1, 1e-01, 1e-02, 1e-03, 1e-04, 1e-05]

    workloads = ["unif", "norm", "books", "osm"]
    filters = ["steroids", "steroids_int", "diva_binary_trie", "memento", "grafite",
               "surf", "rosetta", "proteus", "proteus_mistuned", "rencoder",
               "snarf", "oasis"]
    if include_longer_range_tune:
        filters = ["diva", "diva_int", "diva_binary_trie",
                   "memento_shorter_range", "memento_longer_range",
                   "rosetta_shorter_range", "rosetta_longer_range"]
    memory_footprints = [10, 16]
    range_sizes = [0, 4, 8, 12, 16, 20, 24]
    workload_subdir = Path("fpr_bench")

    fig, axes = plt.subplots(nrows=len(memory_footprints) + 1, ncols=len(workloads),
                             sharex=True, figsize=(WIDTH, HEIGHT))
    for i, memory_footprint in enumerate(memory_footprints):
        for j, workload in enumerate(workloads):
            plot_data = {filter: [] for filter in filters}
            speed_plot_data = {filter: [] for filter in filters}
            for filter, range_size in itertools.product(filters, range_sizes):
                file_path = result_dir / workload_subdir / Path(f"{filter}_{memory_footprint}_{workload}_{range_size}.json")
                if not file_path.is_file():
                    continue
                with open(file_path, 'r') as result_file:
                    contents = result_file.read()
                    if len(contents) == 0:
                        continue
                    json_string = "[" + fix_file_contents(contents[:-2]) + "]"
                    result = json.loads(json_string)
                    if result[-1]["bpk"] - (1 if "diva" in filter else 0) - (1 if "steroids" in filter else 0) < memory_footprint + 1:
                        plot_data[filter].append((2 ** range_size, result[-1]["fpr"]))
                        if i == len(memory_footprints) - 1:
                            speed_plot_data[filter].append((2 ** range_size, result[-1]["time_q"] * 1e6 / result[-1]["n_queries"]))
            for filter in filters:
                axes[i][j].plot(*zip(*plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)
                axes[len(memory_footprints)][j].plot(*zip(*speed_plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)
    
    for i, workload in enumerate(workloads):
        axes[0][i].set_title(DATASET_NAMES[workload], fontsize=TITLE_FONT_SIZE)
        axes[-1][i].set_xlabel("Range Size", fontsize=XLABEL_FONT_SIZE)
    for i, memory_footprint in enumerate(memory_footprints):
        axes[i][0].set_ylabel(f"FPR", fontsize=YLABEL_FONT_SIZE)
        axes[i][-1].set_ylabel(f"{memory_footprint} BPK", fontsize=YLABEL_FONT_SIZE)
        axes[i][-1].yaxis.set_label_position("right")
    axes[-1][0].set_ylabel(f"$\\;\\;$Query\\\\Latency [ns/op]", fontsize=YLABEL_FONT_SIZE)
    axes[-1][-1].set_ylabel(f"{memory_footprints[-1]} BPK", fontsize=YLABEL_FONT_SIZE)
    axes[-1][-1].yaxis.set_label_position("right")
    for j in range(len(workloads)):
        for i in range(len(memory_footprints)):
            axes[i][j].set_xscale("log")
            axes[i][j].set_yscale("log")
            axes[i][j].yaxis.set_minor_locator(matplotlib.ticker.LogLocator(numticks=10, subs='auto'))
            axes[i][j].set_xticks([2 ** range_size for range_size in range_sizes], ["$2^{" + str(range_size) + "}$" for range_size in range_sizes], fontsize=XTICK_FONT_SIZE)
            axes[i][j].set_yticks(YTICKS if i > 0 else YTICKS_SMALL)
            axes[i][j].set_ylim(top=1.9)
            axes[i][j].autoscale_view()
            axes[i][j].margins(0.04)
            if j > 0:
                axes[i][j].set_yticklabels([])
        axes[-1][j].set_xscale("log")
        axes[-1][j].set_yscale("log")
        axes[-1][j].set_xticks([2 ** range_size for range_size in range_sizes], ["$2^{" + str(range_size) + "}$" for range_size in range_sizes], fontsize=XTICK_FONT_SIZE)
        axes[-1][j].autoscale_view()
        axes[-1][j].margins(0.04)
        if j > 0:
            axes[-1][j].set_yticklabels([])
    fig.subplots_adjust(hspace=0.1, wspace=0.1)

    legend_lines, legend_labels = axes[1][0].get_legend_handles_labels()
    axes[0][1].legend(legend_lines, legend_labels, loc='upper left', bbox_to_anchor=(-1.475 if include_longer_range_tune else -1.25,
                                                                                     1.4 if include_longer_range_tune else 1.525),
                  fancybox=True, shadow=False, ncol=7, fontsize=LEGEND_FONT_SIZE, frameon=False)
    fig.savefig(output_dir / ("fpr_memento_rosetta_longer_range.pdf" if include_longer_range_tune else "fpr.pdf"),
                bbox_inches='tight', pad_inches=0.01)


def plot_fpr_string(result_dir, output_dir):
    TITLE_FONT_SIZE = 9.5
    LEGEND_FONT_SIZE = 7
    YLABEL_FONT_SIZE = 9.5
    XLABEL_FONT_SIZE = 9.5
    WIDTH = 9.0
    HEIGHT = 3.0
    YTICKS = [1, 1e-01, 1e-02, 1e-03, 1e-04, 1e-05]
    YTICKS_QUERY = [1000, 100, 10, 1]
    DIVA_LOAD_FACTOR = 0.95

    workloads = ["norm", "enwiki", "emails", "quotes"]
    filters = ["diva_binary_trie", "diva", "surf",
               "diva_binary_trie_uncompressed", "diva_uncompressed", "surf_uncompressed"]
    memory_footprints = [12, 14, 16, 18, 20, 22]
    workload_subdir = Path("fpr_bench")

    fig, axes = plt.subplots(nrows=2, ncols=len(workloads),
                             sharex=True, figsize=(WIDTH, HEIGHT))
    for i, workload in enumerate(workloads):
        speed_plot_data = {filter: [] for filter in filters}
        plot_data = {filter: [] for filter in filters}
        for memory_footprint in memory_footprints:
            for filter in filters:
                for compression_suffix in ["", "_uncompressed"]:
                    file_path = result_dir / workload_subdir / Path(f"{filter}_{memory_footprint}_{workload}_string{compression_suffix}.json")
                    if not file_path.is_file():
                        continue
                    with open(file_path, 'r') as result_file:
                        contents = result_file.read()
                        if len(contents) == 0:
                            continue
                        json_string = "[" + fix_file_contents(contents[:-2]) + "]"
                        result = json.loads(json_string)
                        result[-1]["bpk"] -= (1 + result[-1]["bpk"] * (1 - DIVA_LOAD_FACTOR)) if "diva" in filter else 0
                        if workload != "norm":
                            result[-1]["bpk"] -= 1 if filter == "diva_binary_trie" else 0
                        plot_data[filter + compression_suffix].append((result[-1]["bpk"], result[-1]["fpr"]))
                        speed_plot_data[filter + compression_suffix].append((result[-1]["bpk"], result[-1]["time_q"] * 1e6 / result[-1]["n_queries"]))
        for filter in filters:
            filter_style_name = filter
            if "diva_binary_trie" not in filter:
                if workload == "norm":
                    filter_style_name = "diva_compressed" if "diva" in filter else "surf"
                elif "diva" in filter:
                    filter_style_name = "diva_compressed" if filter == "diva" else "diva"
                elif "surf" in filter:
                    filter_style_name = "surf_compressed" if filter == "surf" else "surf"
            axes[0][i].plot(*zip(*plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter_style_name], **LINES_STYLE)
            axes[1][i].plot(*zip(*speed_plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter_style_name], **LINES_STYLE)
            if workload == "norm" and "diva" in filter:
                axes[0][i].plot(*zip(*plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS["diva"], **LINES_STYLE)
                axes[1][i].plot(*zip(*speed_plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS["diva"], **LINES_STYLE)
    
    for i, workload in enumerate(workloads):
        axes[0][i].set_title(DATASET_NAMES[workload], fontsize=TITLE_FONT_SIZE)
        axes[1][i].set_xlabel("Space [BPK]", fontsize=XLABEL_FONT_SIZE)
    axes[0][0].set_ylabel("FPR", fontsize=YLABEL_FONT_SIZE)
    axes[1][0].set_ylabel("$\\;\\;$Query\\\\Latency [ns/op]", fontsize=YLABEL_FONT_SIZE)
    for ax in list(axes.flatten()):
        ax.set_xticks(memory_footprints)
        ax.set_xlim(memory_footprints[0] - 1, memory_footprints[-1] + 1)
        ax.autoscale_view()
        ax.margins(0.04)
        ax.xaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(1))
    for i in range(len(workloads)):
        if i == 0:
            axes[0][i].set_yscale("log")
            axes[0][i].yaxis.set_minor_locator(matplotlib.ticker.LogLocator(numticks=10, subs='auto'))
            axes[0][i].set_yticks(YTICKS)
        else:
            axes[0][i].set_ylim(bottom=0.0, top=1.0)
            axes[0][i].set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
            axes[0][i].yaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(0.05))
            axes[0][i].set_ylim(bottom=0.0)
        #axes[1][i].set_yscale("log")
        axes[1][i].set_ylim(bottom=0, top=4000)
        axes[1][i].yaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(200))
    fig.subplots_adjust(wspace=0.3, hspace=0.15)

    legend_lines, legend_labels = axes[0][1].get_legend_handles_labels()
    legend_lines[4], legend_lines[2] = legend_lines[2], legend_lines[4]
    legend_labels[4], legend_labels[2] = legend_labels[2], legend_labels[4]
    legend_lines[4], legend_lines[5] = legend_lines[5], legend_lines[4]
    legend_labels[4], legend_labels[5] = legend_labels[5], legend_labels[4]
    axes[0][1].legend(legend_lines, legend_labels, loc='upper left', bbox_to_anchor=(-1.585, 1.575),
                      fancybox=True, shadow=False, ncol=3, fontsize=LEGEND_FONT_SIZE, frameon=False)
    fig.savefig(output_dir / "fpr_string.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_fpr_memory(result_dir, output_dir):
    TITLE_FONT_SIZE = 9.5
    LEGEND_FONT_SIZE = 7
    YLABEL_FONT_SIZE = 9.5
    XLABEL_FONT_SIZE = 9.5
    XTICK_FONT_SIZE = 8
    XPADDING = 1
    WIDTH = 3
    HEIGHT = 1.35
    YTICKS = [1, 1e-01, 1e-02, 1e-03, 1e-04, 1e-05]

    workloads = ["unif", "osm"]
    filters = ["diva", "diva_int", "diva_binary_trie", "memento", "grafite",
               "surf", "rosetta", "proteus", "proteus_mistuned", "rencoder",
               "snarf", "oasis"]
    memory_footprints = [8, 10, 12, 14, 16, 18]
    RANGE_SIZE = 8
    workload_subdir = Path("fpr_bench")

    fig, axes = plt.subplots(nrows=1, ncols=len(workloads),
                             sharex=True, figsize=(WIDTH, HEIGHT))
    for i, workload in enumerate(workloads):
        plot_data = {filter: [] for filter in filters}
        for memory_footprint, filter in itertools.product(memory_footprints, filters):
            file_path = result_dir / workload_subdir / Path(f"{filter}_{memory_footprint}_{workload}_{RANGE_SIZE}.json")
            if not file_path.is_file():
                continue
            with open(file_path, 'r') as result_file:
                contents = result_file.read()
                if len(contents) == 0:
                    continue
                json_string = "[" + fix_file_contents(contents[:-2]) + "]"
                result = json.loads(json_string)
                plot_data[filter].append((result[-1]["bpk"] - (1 if "diva" in filter else 0), result[-1]["fpr"]))
        for filter in filters:
            axes[i].plot(*zip(*plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)
    
    for i, workload in enumerate(workloads):
        axes[i].set_title(DATASET_NAMES[workload], fontsize=TITLE_FONT_SIZE)
        axes[i].set_xlabel("Space [BPK]", fontsize=XLABEL_FONT_SIZE)
    axes[0].set_ylabel(f"FPR", fontsize=YLABEL_FONT_SIZE)
    for i in range(len(workloads)):
            axes[i].set_yscale("log")
            axes[i].yaxis.set_minor_locator(matplotlib.ticker.LogLocator(numticks=10, subs='auto'))
            axes[i].set_xticks(memory_footprints)
            axes[i].set_yticks(YTICKS)
            axes[i].set_ylim(top=1.9)
            axes[i].autoscale_view()
            axes[i].margins(0.04)
            if i > 0:
                axes[i].set_yticklabels([])
    plt.xlim(memory_footprints[0] - XPADDING, memory_footprints[-1] + XPADDING)
    fig.subplots_adjust(hspace=0.1, wspace=0.1)

    legend_lines, legend_labels = axes[0].get_legend_handles_labels()
    axes[0].legend(legend_lines, legend_labels, loc='upper left', bbox_to_anchor=(2.15, 1.3),
                   fancybox=True, shadow=False, ncol=1, fontsize=LEGEND_FONT_SIZE, frameon=False)
    fig.savefig(output_dir / "fpr_memory.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_true(result_dir, output_dir):
    LEGEND_FONT_SIZE = 8
    YLABEL_FONT_SIZE = 11.5
    XLABEL_FONT_SIZE = 11.5
    XTICK_FONT_SIZE = 9
    WIDTH = 3.5
    HEIGHT = 1.5
    XTICKS = [2 ** i for i in range(0, 25, 4)]
    XTICK_LABELS = ["$2^{" + str(i) + "}$" for i in range(0, 25, 4)]
    YTICKS = [1e6, 1e5, 1e4, 1e3, 1e2]

    WORKLOAD = "unif"
    filters = ["steroids", "steroids_int", "diva_binary_trie", "memento", "grafite",
               "surf", "rosetta", "proteus", "rencoder", "snarf", "oasis"]
    workload_subdir = Path("true_bench")

    fig, axes = plt.subplots(nrows=1, ncols=2, sharey='row', figsize=(WIDTH, HEIGHT))
    memory_footprints = [10, 12, 14, 16, 18, 20]
    plot_data_memory = {filter: [] for filter in filters}
    for filter, memory_footprint in itertools.product(filters, memory_footprints):
        file_path = result_dir / workload_subdir / (Path(f"{filter}_{memory_footprint}_{WORKLOAD}.json") if filter == "diva_binary_trie" else Path(f"{filter}_{memory_footprint}_{WORKLOAD}_short.json"))
        if not file_path.is_file():
            continue
        with open(file_path, 'r') as result_file:
            contents = result_file.read()
            if len(contents) == 0:
                continue
            json_string = "[" + fix_file_contents(contents[:-2]) + "]"
            result = json.loads(json_string)
            plot_data_memory[filter].append((result[-1]["bpk"] - (1 if "diva" in filter else 0) - (1 if "steroids" in filter else 0),
                                      result[-1]["time_q"] * 1e6 / result[-1]["n_queries"]))

    range_sizes = [0, 4, 8, 12, 16, 20, 24]
    MEMORY_FOOTPRINT = 16
    plot_data_range_size = {filter: [] for filter in filters}
    for filter, range_size in itertools.product(filters, range_sizes):
        file_path = result_dir / workload_subdir / Path(f"{filter}_{MEMORY_FOOTPRINT}_{WORKLOAD}_{range_size}.json")
        if not file_path.is_file():
            continue
        with open(file_path, 'r') as result_file:
            contents = result_file.read()
            if len(contents) == 0:
                continue
            json_string = "[" + fix_file_contents(contents[:-2]) + "]"
            result = json.loads(json_string)
            plot_data_range_size[filter].append((2 ** range_size, result[-1]["time_q"] * 1e6 / result[-1]["n_queries"]))

    for filter in filters:
        axes[0].plot(*zip(*plot_data_memory[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)
        axes[1].plot(*zip(*plot_data_range_size[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)

    y_label = DATASET_NAMES[WORKLOAD if WORKLOAD != "real" else "books"] + "\nQuery Latency [ns/op]" 
    axes[0].set_ylabel(y_label, fontsize=YLABEL_FONT_SIZE)
    axes[0].set_xlabel("Space [BPK]", fontsize=XLABEL_FONT_SIZE)
    axes[0].set_xticks(memory_footprints)
    axes[1].set_xlabel("Range Size", fontsize=XLABEL_FONT_SIZE)
    axes[0].text(9.5, 2.5e5, RANGE_LENGTH_TAGS["short"], fontsize=XLABEL_FONT_SIZE)
    axes[1].text(1, 2.5e5, "16 BPK", fontsize=XLABEL_FONT_SIZE)

    for ax in axes.flatten():
        ax.set_yscale('log')
        ax.yaxis.set_minor_locator(matplotlib.ticker.LogLocator(numticks=10, subs='auto'))
        ax.set_yticks(YTICKS)
    axes[1].set_xscale("log")
    axes[1].set_xticks(XTICKS, XTICK_LABELS, fontsize=XTICK_FONT_SIZE)
    fig.subplots_adjust(wspace=0.1)

    legend_lines, legend_labels = axes[0].get_legend_handles_labels()
    axes[1].legend(legend_lines, legend_labels, loc='upper left', bbox_to_anchor=(1.025, 1.25),
                   fancybox=True, shadow=False, ncol=1, fontsize=LEGEND_FONT_SIZE, frameon=False)
    fig.savefig(output_dir / "true.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_construction(result_dir, output_dir):
    LEGEND_FONT_SIZE = 8
    YLABEL_FONT_SIZE = 10.0
    XLABEL_FONT_SIZE = 10.5
    WIDTH = 4 * 21 / 30
    HEIGHT = 3 * 21 / 30
    BARW = 0.1
    GROUP_GAP = 0.4
    ALPHA = 0.7
    ALPHA_MODELING = 0.25
    PATTERN_DENSITY = 2
    matplotlib.rcParams["hatch.linewidth"] = 0.3

    filters = ["diva", "diva_int", "diva_binary_trie", "memento", "grafite",
               "surf", "rosetta", "proteus", "rencoder", "snarf", "oasis"]
    log_number_of_keys = [5, 6, 7, 8]
    workload_subdir = Path("construction_bench")

    # Width of one block of bars, plus a gap so adjacent blocks are separated.
    TICKW = len(filters) * BARW + GROUP_GAP
    # Offset from a block's left edge to its center, used to place the x-ticks.
    BLOCK_CENTER = (len(filters) - 1) * BARW / 2

    fig, ax = plt.subplots(figsize=(WIDTH, HEIGHT))
    ax.set_ylim(bottom=0, top=600)
    for i, logn in enumerate(log_number_of_keys):
        for j, filter in enumerate(filters):
            file_path = result_dir / workload_subdir / Path(f"{filter}_16_unif_{logn}.json")
            if not file_path.is_file():
                continue
            with open(file_path, 'r') as result_file:
                contents = result_file.read()
                if len(contents) == 0:
                    continue
                json_string = "[" + fix_file_contents(contents[:-2]) + "]"
                result = json.loads(json_string)
                build_time = result[0]["construction_time"] * 1e6 / result[0]["n_keys"]
                ax.bar(j * BARW + TICKW * i, build_time, BARW, color=RANGE_FILTERS_STYLE_KWARGS[filter]["color"],
                       hatch=RANGE_FILTERS_HATCHES[filter] * PATTERN_DENSITY, alpha=ALPHA)
                if "modeling_time" in result[0]:
                    modeling_time = result[0]["modeling_time"] * 1e6 / result[0]["n_keys"]
                    ax.bar(j * BARW + TICKW * i, modeling_time, BARW, bottom=build_time, label="_nolegend_",
                           color=RANGE_FILTERS_STYLE_KWARGS[filter]["color"],
                           hatch=RANGE_FILTERS_HATCHES[filter] * PATTERN_DENSITY,
                           alpha=ALPHA_MODELING)

    ax.set_ylabel("Construction Time [ns/key]", fontsize=YLABEL_FONT_SIZE)
    ax.set_xticks([TICKW * i + BLOCK_CENTER for i in range(len(log_number_of_keys))], [f"$10^{logn}$" for logn in log_number_of_keys])
    ax.set_xlabel('Number of Keys', fontsize=XLABEL_FONT_SIZE)
    ax.yaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(100))

    ax.text(TICKW * 0 + 0.58, 565, "700.0", fontsize=0.7*XLABEL_FONT_SIZE)
    ax.text(TICKW * 1 + 0.575, 565, "2234.0", fontsize=0.7*XLABEL_FONT_SIZE)

    legend_handles = [mpatches.Patch(facecolor=RANGE_FILTERS_STYLE_KWARGS[filter]["color"], alpha=ALPHA,
                                     hatch=RANGE_FILTERS_HATCHES[filter] * 2 * PATTERN_DENSITY,
                                     label=RANGE_FILTERS_STYLE_KWARGS[filter]["label"]) for filter in filters]
    ax.legend(handles=legend_handles, loc="center left", bbox_to_anchor=(1, 0.491),
              fancybox=True, shadow=False, ncol=1, fontsize=LEGEND_FONT_SIZE, frameon=False)

    fig.savefig(output_dir / "construction.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_expansion(result_dir, output_dir):
    LEGEND_FONT_SIZE = 7
    YLABEL_FONT_SIZE = 9.5
    XLABEL_FONT_SIZE = 9.5
    WIDTH = 3.5
    HEIGHT = 3.5
    FRAC_EXPANSION_COUNT = 4
    MEMORY_FOOTPRINT = 16
    N_EXPANSIONS = 6
    XTICK_FONT_SIZE = 9
    XTICKS = [2 ** (i - N_EXPANSIONS) for i in range(N_EXPANSIONS + 1)]
    XTICK_LABELS = ["$\\frac{1}{" + str(2 ** (N_EXPANSIONS - i)) + "}$" for i in range(N_EXPANSIONS)] + ["$1$"]
    YTICKS = [1, 1e-01, 1e-02, 1e-03]
    YTICKS_MEMORY = [15, 20, 25, 30, 35, 40]

    filters = ["diva", "diva_int", "diva_binary_trie", "memento_expandable",
               "rosetta", "rencoder", "snarf"]
    range_sizes = ["short", "long"]
    workload_subdir = Path("expansion_bench")
    WORKLOAD = "books"

    fig, axes = plt.subplots(nrows=2, ncols=2, sharex=True, figsize=(WIDTH, HEIGHT))
    plot_data = [{filter: [] for filter in filters} for _ in range(len(range_sizes) + 2)]
    for i, range_size in enumerate(range_sizes):
        for filter in filters:
            memory_footprint = MEMORY_FOOTPRINT - (1 if "diva" in filter else 0)
            file_path = result_dir / workload_subdir / Path(f"{filter}_{memory_footprint}_{WORKLOAD}_{range_size}.json")
            if not file_path.is_file():
                continue
            with open(file_path, 'r') as result_file:
                contents = result_file.read()
                if len(contents) == 0:
                    continue
                json_string = "[" + fix_file_contents(contents[:-2]) + "]"
                result = json.loads(json_string)
                for j, entry in enumerate(result[1:]):
                    current_dataset_fraction = 2 ** (j / FRAC_EXPANSION_COUNT - N_EXPANSIONS)
                    plot_data[i][filter].append([current_dataset_fraction, entry["fpr"]])
                    plot_data[2][filter].append([current_dataset_fraction, entry["bpk"]])
                    if "time_i" in entry:
                        n_inserts = entry["n_keys"] - result[j]["n_keys"]
                        plot_data[3][filter].append([current_dataset_fraction, entry["time_i"] * 1e6 / n_inserts])
    for filter in filters:
        plot_data[0][filter] = plot_data[0][filter][:-1]
        plot_data[1][filter] = plot_data[1][filter][:-1]
        plot_data[2][filter] = plot_data[2][filter][:-1]
        if filter != "memento_expandable":
            for i in range(2, 4):
                for j in range(len(plot_data[i][filter]) // 2):
                    plot_data[i][filter][j][1] += plot_data[i][filter][j + len(plot_data[i][filter]) // 2][1]
                    plot_data[i][filter][j][1] /= 2
                plot_data[i][filter] = plot_data[i][filter][:len(plot_data[i][filter]) // 2]
    for i in range(len(range_sizes) + 2):
        for filter in filters:
            tmp_plot_data = list(zip(*plot_data[i][filter]))
            if i >= len(range_sizes):
                if filter == "memento_expandable" or (filter in ["rosetta", "rencoder"] and i == 2):
                    axes[1][i - 2].plot(*tmp_plot_data, **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)
                else:
                    axes[1][i - 2].plot(tmp_plot_data[0][::2], tmp_plot_data[1][::2], **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)
            elif len(tmp_plot_data) > 0:
                axes[0][i].plot(tmp_plot_data[0][::2], tmp_plot_data[1][::2], **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)

    for ax in axes.flatten():
        ax.set_xscale("log")
        ax.minorticks_off()
        ax.set_xticks(XTICKS, XTICK_LABELS, fontsize=XTICK_FONT_SIZE)
    for i in range(2):
        axes[1][i].set_xlabel("Dataset Fraction", fontsize=XLABEL_FONT_SIZE)
    for i, j in ((0, 0), (0, 1), (1, 1)):
        if i == 0:
            axes[i][j].set_yscale("log")
            axes[i][j].set_ylim(top=1.9)
            axes[i][j].set_yticks(YTICKS)
        else:
            axes[i][j].set_yscale("log")
        axes[i][j].yaxis.set_minor_locator(matplotlib.ticker.LogLocator(numticks=10, subs="auto"))
    axes[1][0].yaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(1))
    axes[1][0].set_ylim(bottom=13, top=40)
    axes[1][0].set_yticks(YTICKS_MEMORY)

    axes[0][0].text(0.24, 3.4e-1 * YTICKS[-1], RANGE_LENGTH_TAGS[range_sizes[0]], fontsize=XLABEL_FONT_SIZE)
    axes[0][0].set_ylabel("FPR", fontsize=YLABEL_FONT_SIZE)

    axes[0][1].text(0.24, 3.4e-1 * YTICKS[-1], RANGE_LENGTH_TAGS[range_sizes[1]], fontsize=XLABEL_FONT_SIZE)
    axes[0][1].set_yticklabels([])

    axes[1][0].set_ylabel("Space [BPK]", fontsize=YLABEL_FONT_SIZE)
    axes[1][1].yaxis.set_label_position("right")
    axes[1][1].yaxis.tick_right()
    axes[1][1].set_ylabel("Insert Latency [ns/op]", fontsize=YLABEL_FONT_SIZE)

    legend_lines, legend_labels = axes[1][1].get_legend_handles_labels()
    axes[0][1].legend(legend_lines, legend_labels, loc="upper left",
                      bbox_to_anchor=(-1.42,1.35), fancybox=True,
                      shadow=False, ncol=(len(filters) + 1) // 2,
                      fontsize=LEGEND_FONT_SIZE, frameon=False)
    fig.subplots_adjust(hspace=0.15, wspace=0.1)
    fig.savefig(output_dir / "expansion.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_delete(result_dir, output_dir):
    LEGEND_FONT_SIZE = 7
    YLABEL_FONT_SIZE = 9.5
    XLABEL_FONT_SIZE = 9.5
    WIDTH = 1.8
    HEIGHT = 1.7

    filters = ["diva", "diva_int", "diva_binary_trie", "memento", "snarf"]
    range_sizes = ["short", "long"]
    memory_footprints = [10, 12, 14, 16, 18, 20]
    workload_subdir = Path("delete_bench")

    fig, ax = plt.subplots(nrows=1, ncols=1, figsize=(WIDTH, HEIGHT))
    plot_data = {filter: [] for filter in filters}
    for i, range_size in enumerate(range_sizes):
        for filter, memory_footprint in itertools.product(filters, memory_footprints):
            file_path = result_dir / workload_subdir / Path(f"{filter}_{memory_footprint}_unif_{range_size}.json")
            if not file_path.is_file():
                continue
            with open(file_path, 'r') as result_file:
                contents = result_file.read()
                if len(contents) == 0:
                    continue
                json_string = "[" + fix_file_contents(contents[:-2]) + "]"
                result = json.loads(json_string)
                n_deletes = result[0]["n_keys"] / 20
                plot_data[filter].append([result[-1]["bpk"] - (1 if "diva" in filter else 0),
                                          result[-1]["time_d"] * 1e6 / n_deletes])
    for filter in filters:
        for i in range(len(plot_data[filter]) // 2):
            plot_data[filter][i][1] += plot_data[filter][i + len(plot_data[filter]) // 2][1]
            plot_data[filter][i][1] /= 2
        plot_data[filter] = plot_data[filter][:len(plot_data[filter]) // 2]
        ax.plot(*zip(*plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)

    ax.set_xlabel("Space [BPK]", fontsize=XLABEL_FONT_SIZE)
    ax.set_xticks(memory_footprints)
    ax.set_ylabel("Delete Latency [ns/op]", fontsize=YLABEL_FONT_SIZE)
    ax.set_ylim(bottom=-0.0000003)
    ax.yaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(1000))

    legend_lines, legend_labels = ax.get_legend_handles_labels()
    ax.legend(legend_lines, legend_labels, loc="upper left", bbox_to_anchor=(1.0,0.8),
              fancybox=True, shadow=False, ncol=1, fontsize=LEGEND_FONT_SIZE)
    fig.savefig(output_dir / "delete.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_wiredtiger(result_dir, output_dir):
    LEGEND_FONT_SIZE = 7
    TITLE_FONT_SIZE = 9.5
    YLABEL_FONT_SIZE = 9.5
    XLABEL_FONT_SIZE = 9.5
    WIDTH = 1.8
    HEIGHT = 1.7
    N_EXPANSIONS = 6
    XTICK_FONT_SIZE = 9
    XTICKS = [2 ** (i - N_EXPANSIONS) for i in range(N_EXPANSIONS + 1)]
    XTICK_LABELS = ["$\\frac{1}{" + str(2 ** (N_EXPANSIONS - i)) + "}$" for i in range(N_EXPANSIONS)] + ["$1$"]

    filters = ["diva", "diva_int", "diva_binary_trie", "memento_expandable", "base"]
    RANGE_SIZE = "short"
    MEMORY_FOOTPRINT = 16
    workload_subdir = Path("wiredtiger_bench")

    fig, ax = plt.subplots(nrows=1, ncols=1, figsize=(WIDTH, HEIGHT))
    plot_data = {filter: [] for filter in filters}
    for filter in filters:
        file_path = result_dir / workload_subdir / Path(f"{filter}_{MEMORY_FOOTPRINT - (1 if "diva" in filter else 0)}_unif_{RANGE_SIZE}.json")
        if not file_path.is_file():
            continue
        with open(file_path, 'r') as result_file:
            contents = result_file.read()
            if len(contents) == 0:
                continue
            json_string = "[" + fix_file_contents(contents[:-2]) + "]"
            result = json.loads(json_string)
            for i, entry in enumerate(result[1:]):
                plot_data[filter].append([2 ** (i - N_EXPANSIONS), entry["time_q"] * 1e6 / entry["n_queries"]])
    for filter in filters:
        ax.plot(*zip(*plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)

    ax.set_xlabel("Dataset Fraction", fontsize=XLABEL_FONT_SIZE)
    ax.set_xscale("log")
    ax.minorticks_off()
    ax.set_xticks(XTICKS, XTICK_LABELS, fontsize=XTICK_FONT_SIZE)
    ax.set_ylabel("$\\;\\;\\;$End-to-End\\\\Query Latency [ns/op]", fontsize=YLABEL_FONT_SIZE)
    ax.set_yscale("log")
    ax.text(0.25, 200, RANGE_LENGTH_TAGS[RANGE_SIZE], fontsize=XLABEL_FONT_SIZE)

    legend_lines, legend_labels = ax.get_legend_handles_labels()
    ax.legend(legend_lines, legend_labels, loc="upper left", bbox_to_anchor=(1.0,0.8),
              fancybox=True, shadow=False, ncol=1, fontsize=LEGEND_FONT_SIZE)
    fig.savefig(output_dir / "wiredtiger.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_delete_wiredtiger(result_dir, output_dir):
    LEGEND_FONT_SIZE = 7
    TITLE_FONT_SIZE = 9.5
    YLABEL_FONT_SIZE = 9.5
    XLABEL_FONT_SIZE = 9.5
    WIDTH = 3.35
    HEIGHT = 1.55
    N_EXPANSIONS = 6
    N_DELETES = 500000
    XTICK_FONT_SIZE = 9
    XTICKS = [2 ** (i - N_EXPANSIONS) for i in range(N_EXPANSIONS + 1)]
    XTICK_LABELS = ["$\\frac{1}{" + str(2 ** (N_EXPANSIONS - i)) + "}$" for i in range(N_EXPANSIONS)] + ["$1$"]

    filters = ["diva", "diva_int", "diva_binary_trie", "memento_expandable", "snarf"]
    RANGE_SIZE = "short"
    MEMORY_FOOTPRINT = 16
    workload_subdir = Path("delete_bench")

    fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(WIDTH, HEIGHT))

    delete_data = {filter: [] for filter in filters}
    for filter in filters:
        file_path = result_dir / workload_subdir / Path(f"{filter}_{MEMORY_FOOTPRINT}_unif.json")
        if not file_path.is_file():
            continue
        with open(file_path, 'r') as result_file:
            contents = result_file.read()
            if len(contents) == 0:
                continue
            json_string = "[" + fix_file_contents(contents[:-2]) + "]"
            result = json.loads(json_string)
            for i in range((min(len(result) - 1, N_EXPANSIONS + 1))):
                entry = result[i + 1]
                delete_data[filter].append([2 ** (i - N_EXPANSIONS), entry["time_d"] * 1e6 / N_DELETES])
    for filter in filters:
        axes[0].plot(*zip(*delete_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)

    filters = ["steroids", "steroids_int", "diva_binary_trie", "memento_expandable", "base"]
    workload_subdir = Path("wiredtiger_bench")

    wiredtiger_data = {filter: [] for filter in filters}
    for filter in filters:
        file_path = result_dir / workload_subdir / Path(f"{filter}_{MEMORY_FOOTPRINT - (1 if "diva" in filter else 0) - (1 if "steroids" in filter else 0)}_unif_{RANGE_SIZE}.json")
        if not file_path.is_file():
            continue
        with open(file_path, 'r') as result_file:
            contents = result_file.read()
            if len(contents) == 0:
                continue
            json_string = "[" + fix_file_contents(contents[:-2]) + "]"
            result = json.loads(json_string)
            for i in range(min(len(result) - 1, N_EXPANSIONS + 1)):
                entry = result[i + 1]
                wiredtiger_data[filter].append([2 ** (i - N_EXPANSIONS), entry["time_q"] * 1e6 / entry["n_queries"]])
    for filter in filters:
        axes[1].plot(*zip(*wiredtiger_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)

    for ax in axes:
        ax.set_xlabel("Dataset Fraction", fontsize=XLABEL_FONT_SIZE)
        ax.set_xscale("log")
        ax.minorticks_off()
        ax.set_xticks(XTICKS, XTICK_LABELS, fontsize=XTICK_FONT_SIZE)
        ax.set_yscale("log")
    axes[0].set_ylabel("Delete Latency [ns/op]", fontsize=YLABEL_FONT_SIZE)
    axes[1].set_ylabel("$\\;\\;\\;$End-to-End\\\\Query Latency [ns/op]", fontsize=YLABEL_FONT_SIZE)
    axes[1].yaxis.tick_right()
    axes[1].yaxis.set_label_position("right")
    axes[1].text(0.2, 200, RANGE_LENGTH_TAGS[RANGE_SIZE], fontsize=XLABEL_FONT_SIZE)

    legend_lines, legend_labels = axes[1].get_legend_handles_labels()
    legend_lines.insert(3, axes[0].get_legend_handles_labels()[0][-1])
    legend_labels.insert(3, axes[0].get_legend_handles_labels()[1][-1])
    axes[1].legend(legend_lines, legend_labels, loc="upper left", bbox_to_anchor=(-1.09,1.35),
                   fancybox=True, shadow=False, ncol=3, fontsize=LEGEND_FONT_SIZE, frameon=False)
    fig.subplots_adjust(hspace=0.1, wspace=0.1)
    fig.savefig(output_dir / "delete_wiredtiger.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_concurrency(result_dir, output_dir):
    LEGEND_FONT_SIZE = 7
    TITLE_FONT_SIZE = 9.5
    YLABEL_FONT_SIZE = 9.5
    XLABEL_FONT_SIZE = 9.5
    WIDTH = 3.35
    HEIGHT = 1.55
    XTICK_FONT_SIZE = 9

    filters = ["diva_int", "diva", "diva_binary_trie"]
    datasets = ["books", "books_query"]
    MEMORY_FOOTPRINT = 16
    num_threads = [1, 2, 4, 8]
    workload_subdir = Path("concurrency_bench")

    fig, axes = plt.subplots(nrows=1, ncols=2, sharey=True, figsize=(WIDTH, HEIGHT))

    insert_throughput_data = {filter: [] for filter in filters}
    mixed_throughput_data = {filter: [] for filter in filters}
    for dataset, filter, num_thread in itertools.product(datasets, filters, num_threads):
        memory_footprint = MEMORY_FOOTPRINT - (1 if "diva" in filter else 0)
        file_path = result_dir / workload_subdir / Path(f"{filter}_{memory_footprint}_{dataset}_{num_thread}.json")
        if not file_path.is_file():
            break
        with open(file_path, 'r') as result_file:
            contents = result_file.read()
            if len(contents) == 0:
                continue
            json_string = "[" + fix_file_contents(contents[:-2]) + "]"
            result = json.loads(json_string)[-1]
            num_ops = result["n_keys"] + result["n_queries"]
            new_entry = [num_thread, num_ops / (result["time_o"] * 1e3)]
            if "query" in dataset:
                mixed_throughput_data[filter].append(new_entry)
            else:
                insert_throughput_data[filter].append(new_entry)
    for filter in filters:
        axes[0].plot(*zip(*insert_throughput_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)
        axes[1].plot(*zip(*mixed_throughput_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)

    axes[0].set_title("Inserts", fontsize=TITLE_FONT_SIZE)
    axes[1].set_title("Inserts + Queries", fontsize=TITLE_FONT_SIZE)

    for ax in axes:
        ax.set_xscale("log")
        ax.minorticks_off()
        ax.set_xticks(num_threads, [str(num_thread) for num_thread in num_threads], fontsize=XTICK_FONT_SIZE)
        ax.set_xlabel("Number of Threads", fontsize=XLABEL_FONT_SIZE)
        ax.yaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(0.5))
        ax.set_ylim(bottom=-0.1, top=6)
    axes[0].set_ylabel("Throughput [Mop/s]", fontsize=YLABEL_FONT_SIZE)

    # Create proxies: same color and linestyle, but NO marker
    legend_proxies = []
    for filter in filters:
        RANGE_FILTER_STYLE_KWARGS = deepcopy(RANGE_FILTERS_STYLE_KWARGS[filter])
        RANGE_FILTER_STYLE_KWARGS["marker"] = ""
        RANGE_FILTER_STYLE_KWARGS["linewidth"] = 0.8
        legend_proxies.append(mlines.Line2D([], [], **RANGE_FILTER_STYLE_KWARGS))
    axes[1].legend(handles=legend_proxies, loc="upper left", bbox_to_anchor=(-1.125, 1.35),
                   fancybox=True, shadow=False, ncol=3, fontsize=LEGEND_FONT_SIZE, frameon=False)
    fig.subplots_adjust(hspace=0.1, wspace=0.1)
    fig.savefig(output_dir / "concurrency.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_adapt(result_dir, output_dir):
    TITLE_FONT_SIZE = 9.5
    LEGEND_FONT_SIZE = 7
    YLABEL_FONT_SIZE = 9.5
    XLABEL_FONT_SIZE = 9.5
    WIDTH = 6.5
    HEIGHT = 2.75
    YTICKS = [1, 1e-01, 1e-02, 1e-03, 1e-04, 1e-05]
    DIVA_LOAD_FACTOR = 0.95

    workloads = ["enwiki", "emails", "quotes"]
    filters = ["diva_binary_trie", "diva_binary_trie_no_adapt", "surf"]
    memory_footprints = [12, 14, 16, 18, 20, 22]
    workload_subdir = Path("adapt_bench")

    fig, axes = plt.subplots(nrows=2, ncols=len(workloads),
                             sharex=True, figsize=(WIDTH, HEIGHT))
    for i, workload in enumerate(workloads):
        speed_plot_data = {filter: [] for filter in filters}
        plot_data = {filter: [] for filter in filters}
        for memory_footprint in memory_footprints:
            for filter in filters:
                file_path = result_dir / workload_subdir / Path(f"{filter}_{memory_footprint}_{workload}_string.json")
                if filter == "diva_binary_trie_no_adapt":
                    file_path = result_dir / workload_subdir / Path(f"diva_binary_trie_{memory_footprint}_{workload}_string_no_adapt.json")
                if not file_path.is_file():
                    continue
                with open(file_path, 'r') as result_file:
                    contents = result_file.read()
                    if len(contents) == 0:
                        continue
                    json_string = "[" + fix_file_contents(contents[:-2]) + "]"
                    result = json.loads(json_string)
                    result[-1]["bpk"] -= (1 + result[-1]["bpk"] * (1 - DIVA_LOAD_FACTOR)) if "diva" in filter else 0
                    result[-1]["bpk"] -= 1 if filter == "diva_binary_trie" else 0
                    plot_data[filter].append((result[-1]["bpk"], result[-1]["fpr"]))
                    speed_plot_data[filter].append((result[-1]["bpk"], result[-1]["time_q"] * 1e6 / result[-1]["n_queries"]))
        for filter in filters:
            filter_style_name = "surf_compressed" if filter == "surf" else filter
            axes[0][i].plot(*zip(*plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter_style_name], **LINES_STYLE)
            axes[1][i].plot(*zip(*speed_plot_data[filter]), **RANGE_FILTERS_STYLE_KWARGS[filter_style_name], **LINES_STYLE)
    
    for i, workload in enumerate(workloads):
        axes[0][i].set_title(DATASET_NAMES[workload], fontsize=TITLE_FONT_SIZE)
        axes[1][i].set_xlabel("Space [BPK]", fontsize=XLABEL_FONT_SIZE)
    axes[0][0].set_ylabel("FPR", fontsize=YLABEL_FONT_SIZE)
    axes[1][0].set_ylabel("$\\;\\;$Query\\\\Latency [ns/op]", fontsize=YLABEL_FONT_SIZE)
    for ax in list(axes.flatten()):
        ax.set_xticks(memory_footprints)
        ax.set_xlim(memory_footprints[0] - 1, memory_footprints[-1] + 1)
        ax.autoscale_view()
        ax.margins(0.04)
        ax.xaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(1))
    for i in range(len(workloads)):
        axes[0][i].set_yscale("log")
        axes[0][i].yaxis.set_minor_locator(matplotlib.ticker.LogLocator(numticks=10, subs='auto'))
        axes[0][i].set_ylim(top=1.9)
        axes[0][i].set_yticks(YTICKS)
        axes[0][i].set_ylim(bottom=1e-3, top=1)
        axes[1][i].set_ylim(bottom=0.0, top=2500)
        axes[1][i].yaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(200))
    fig.subplots_adjust(wspace=0.3, hspace=0.1)

    legend_lines, legend_labels = axes[0][1].get_legend_handles_labels()
    axes[0][1].legend(legend_lines, legend_labels, loc='upper left', bbox_to_anchor=(-1.45, 1.475),
                      fancybox=True, shadow=False, ncol=5, fontsize=LEGEND_FONT_SIZE, frameon=False)
    fig.savefig(output_dir / "adapt.pdf", bbox_inches='tight', pad_inches=0.01)


def plot_mixed(result_dir, output_dir):
    LEGEND_FONT_SIZE = 8
    YLABEL_FONT_SIZE = 11.5
    XLABEL_FONT_SIZE = 11.5
    XTICK_FONT_SIZE = 9
    WIDTH = 3.5
    HEIGHT = 1.5
    XTICKS = [2 ** i for i in range(0, 25, 4)]
    XTICK_LABELS = ["$2^{" + str(i) + "}$" for i in range(0, 25, 4)]
    YTICKS = [1e6, 1e5, 1e4, 1e3, 1e2]
    XPADDING = 1

    workloads = ["unif", "books"]
    filters = ["diva", "diva_int", "memento", "grafite", "surf", "rosetta",
               "proteus", "rencoder", "snarf", "oasis"]
    workload_subdir = Path("mixed_bench")

    fig, axes = plt.subplots(nrows=len(workloads), ncols=2, 
                             sharey='row', sharex='col', figsize=(WIDTH, len(workloads) * HEIGHT))
    RANGE_SIZE = 12
    memory_footprints = [10, 12, 14, 16, 18, 20]
    plot_data_memory = [{filter: [] for filter in filters},
                        {filter: [] for filter in filters}]
    for i, workload in enumerate(workloads):
        for filter, memory_footprint in itertools.product(filters, memory_footprints):
            file_path = result_dir / workload_subdir / Path(f"{filter}_{memory_footprint}_{workload}_{RANGE_SIZE}.json")
            if not file_path.is_file():
                continue
            with open(file_path, 'r') as result_file:
                contents = result_file.read()
                if len(contents) == 0:
                    continue
                json_string = "[" + fix_file_contents(contents[:-2]) + "]"
                result = json.loads(json_string)
                plot_data_memory[i][filter].append((result[-1]["bpk"] - (1 if "diva" in filter else 0),
                                                    result[-1]["time_q"] * 1e6 / result[-1]["n_queries"]))

    range_sizes = [0, 4, 8, 12, 16, 20, 24]
    MEMORY_FOOTPRINT = 16
    plot_data_range_size = [{filter: [] for filter in filters},
                            {filter: [] for filter in filters}]
    for i, workload in enumerate(workloads):
        for filter, range_size in itertools.product(filters, range_sizes):
            file_path = result_dir / workload_subdir / Path(f"{filter}_{MEMORY_FOOTPRINT}_{workload}_{range_size}.json")
            if not file_path.is_file():
                continue
            with open(file_path, 'r') as result_file:
                contents = result_file.read()
                if len(contents) == 0:
                    continue
                json_string = "[" + fix_file_contents(contents[:-2]) + "]"
                result = json.loads(json_string)
                plot_data_range_size[i][filter].append((2 ** range_size, result[-1]["time_q"] * 1e6 / result[-1]["n_queries"]))

    for i in range(len(workloads)):
        for filter in filters:
            axes[i][0].plot(*zip(*plot_data_memory[i][filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)
            axes[i][1].plot(*zip(*plot_data_range_size[i][filter]), **RANGE_FILTERS_STYLE_KWARGS[filter], **LINES_STYLE)

    axes[0][0].set_ylabel(DATASET_NAMES["unif"], fontsize=YLABEL_FONT_SIZE)
    axes[1][0].set_ylabel(DATASET_NAMES["books"], fontsize=YLABEL_FONT_SIZE)
    axes[1][0].set_xlabel("Space [BPK]", fontsize=XLABEL_FONT_SIZE)
    axes[1][1].set_xlabel("Range Size", fontsize=XLABEL_FONT_SIZE)
    for i in range(len(workloads)):
        axes[i][0].text(9.5, 2.5e5, RANGE_LENGTH_TAGS["short"], fontsize=XLABEL_FONT_SIZE)
        axes[i][1].text(1, 2.5e5, "16 BPK", fontsize=XLABEL_FONT_SIZE)
        axes[i][0].set_xticks(memory_footprints)
        axes[i][0].set_xlim(memory_footprints[0] - XPADDING, memory_footprints[-1] + XPADDING)

    for ax in axes.flatten():
        ax.set_yscale('log')
        ax.xaxis.set_minor_locator(matplotlib.ticker.MultipleLocator(1))
        ax.yaxis.set_minor_locator(matplotlib.ticker.LogLocator(numticks=10, subs='auto'))
        ax.set_yticks(YTICKS)
    for i in range(len(workloads)):
        axes[i][1].set_xscale("log")
        axes[i][1].minorticks_off()
        axes[i][1].set_xticks(XTICKS, XTICK_LABELS, fontsize=XTICK_FONT_SIZE)
    fig.subplots_adjust(wspace=0.1)

    legend_lines, legend_labels = axes[0][1].get_legend_handles_labels()
    axes[0][1].legend(legend_lines, legend_labels, loc='upper left', bbox_to_anchor=(1.025, 0.75),
                      fancybox=True, shadow=False, ncol=1, fontsize=LEGEND_FONT_SIZE)
    fig.savefig(output_dir / "mixed.pdf", bbox_inches='tight', pad_inches=0.01)


PLOTTERS = {"fpr": plot_fpr,
            "fpr_string": plot_fpr_string,
            "fpr_memory": plot_fpr_memory,
            "true": plot_true,
            "construction": plot_construction,
            "expansion": plot_expansion,
            "delete": plot_delete,
            "wiredtiger": plot_wiredtiger,
            "delete_wiredtiger": plot_delete_wiredtiger,
            "concurrency": plot_concurrency,
            "adapt": plot_adapt,
            "mixed": plot_mixed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog='BenchResultPlotter')

    parser.add_argument("-f", "--figures", nargs="+", choices=["all",] + list(PLOTTERS.keys()),
                        default=["all"], type=str, help="The figures to create")
    parser.add_argument("-t", "--timestamp", nargs="?", type=str, help="Result timestamp to process")
    parser.add_argument("--result_dir", default=Path("./results/"),
                        type=Path, help="The directory containing benchmark results")
    parser.add_argument("--figure_dir", default=Path("./figures/"),
                        type=Path, help="The output directory storing the figures")

    args = parser.parse_args()

    EXPERIMENT_TIMESTAMP = Path(sorted(os.listdir(args.result_dir), reverse=True)[0]) if args.timestamp is None \
                                                                                      else args.timestamp
    RESULT_DIR = args.result_dir / EXPERIMENT_TIMESTAMP
    FIGURE_DIR = args.figure_dir / EXPERIMENT_TIMESTAMP
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    logging.info(f"Result Path: {RESULT_DIR}")
    logging.info(f"Ouput Figure Path: {FIGURE_DIR}")
    for figure in (PLOTTERS if "all" in args.figures else args.figures):
        PLOTTERS[figure](RESULT_DIR, FIGURE_DIR)

