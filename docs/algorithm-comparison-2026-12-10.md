# Multi-vehicle warehouse assignment and routing comparison

[简体中文](../docs_zh/algorithm-comparison-2026-12-10.md)

**Experiment dates** December 10–11, 2026

**Current serial matrix** 9 scenarios × 3 task allocators × 8 route planners × 3 seeds, for 648 configuration results

Each of the three added planners, `whca_star`, `ecbs`, and `pibt`, finished **81/81** trials. Serial trials ran to completion or the tick limit. On Large 512, ECBS finished **9/9** trials. Across the three allocators and three seeds its median simulation time was **882.65 seconds**, above the 240-second wall-time limit used in the earlier concurrent MAPF supplement below.

## Current-version serial matrix

The serial CPU matrix covers nine scenarios, three task allocators, eight route planners, and three seeds, for 648 trials. One simulation subprocess ran at a time. **611/648 (94.3%)** finished, and the other 37 reached the tick limit. Simulation time summed to 497.2 minutes. Task fingerprints matched the historical records for each scenario and seed.

The existing 405 trials and the 243 additional trials for `whca_star`, `ecbs`, and `pibt` used the same CPU host and serial execution method. Large 128 uses a uniform 5,000-tick limit. Every other scenario uses 3,000 ticks. The combined trial records are in the project's `tmp/mapf-serial-matrix-2026-12-11/combined-results.json`.

### Serial completion rates

| Route planner | Finished | Tick limit |
| --- | ---: | ---: |
| `shortest_path` | 56/81 (69.1%) | 25 |
| `traffic_aware` | 69/81 (85.2%) | 12 |
| `matrix_routes` | 81/81 (100.0%) | 0 |
| `passage_time_astar` | 81/81 (100.0%) | 0 |
| `passage_time_next_road` | 81/81 (100.0%) | 0 |
| `whca_star` | 81/81 (100.0%) | 0 |
| `ecbs` | 81/81 (100.0%) | 0 |
| `pibt` | 81/81 (100.0%) | 0 |

| Scenario | Finished | Tick limit |
| --- | ---: | ---: |
| Standard 20 | 72/72 | 0 |
| Standard 60 | 68/72 | 4 |
| Standard 150 | 54/72 | 18 |
| Medium 64 | 72/72 | 0 |
| Medium 200 | 69/72 | 3 |
| Medium 450 | 60/72 | 12 |
| Large 128 | 72/72 | 0 |
| Large 256 | 72/72 | 0 |
| Large 512 | 72/72 | 0 |

### Best combinations by scenario

Rankings include combinations that finished all three seeds. Each metric breaks ties in the ranking for the other metric.

| Scenario | Lowest completion ticks | Ticks | Seconds | Lowest simulation time | Ticks | Seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Standard 20 | `hungarian` + `pibt` | 1,546 | 1.53 | `hungarian` + `shortest_path` | 1,555 | 1.49 |
| Standard 60 | `hungarian` + `passage_time_next_road` | 708 | 1.47 | `hungarian` + `pibt` | 718 | 1.10 |
| Standard 150 | `road_greedy` + `passage_time_next_road` | 589 | 2.46 | `hungarian` + `pibt` | 623 | 1.44 |
| Medium 64 | `road_greedy` + `pibt` | 857 | 1.63 | `hungarian` + `shortest_path` | 859 | 1.46 |
| Medium 200 | `road_greedy` + `pibt` | 498 | 1.69 | `road_greedy` + `pibt` | 498 | 1.69 |
| Medium 450 | `hungarian` + `passage_time_astar` | 599 | 6.14 | `road_greedy` + `pibt` | 623 | 2.71 |
| Large 128 | `hungarian` + `traffic_aware` | 2,904 | 15.86 | `hungarian` + `traffic_aware` | 2,904 | 15.86 |
| Large 256 | `hungarian` + `pibt` | 2,069 | 24.85 | `hungarian` + `shortest_path` | 2,072 | 17.98 |
| Large 512 | `hungarian` + `matrix_routes` | 1,703 | 191.32 | `hungarian` + `shortest_path` | 1,765 | 22.59 |

### Task allocators with next-road planning fixed

Each cell gives completions, median completion ticks, and median simulation seconds. Completion ticks use finished trials. Simulation times include valid trials that reached the tick limit.

| Scenario | `fifo` | `road_greedy` | `hungarian` |
| --- | ---: | ---: | ---: |
| Standard 20 | 3/3 / 2,566 / 3.14 | 3/3 / 1,568 / 1.77 | 3/3 / 1,553 / 1.79 |
| Standard 60 | 3/3 / 999 / 2.13 | 3/3 / 715 / 1.49 | 3/3 / 708 / 1.47 |
| Standard 150 | 3/3 / 691 / 4.02 | 3/3 / 589 / 2.46 | 3/3 / 614 / 2.68 |
| Medium 64 | 3/3 / 1,327 / 3.40 | 3/3 / 882 / 2.19 | 3/3 / 862 / 2.11 |
| Medium 200 | 3/3 / 622 / 4.01 | 3/3 / 519 / 2.74 | 3/3 / 516 / 2.72 |
| Medium 450 | 3/3 / 625 / 6.95 | 3/3 / 600 / 5.23 | 3/3 / 608 / 5.32 |
| Large 128 | 3/3 / 4,205 / 44.30 | 3/3 / 2,960 / 31.29 | 3/3 / 2,943 / 31.19 |
| Large 256 | 3/3 / 2,534 / 48.45 | 3/3 / 2,136 / 36.38 | 3/3 / 2,117 / 35.84 |
| Large 512 | 3/3 / 1,899 / 59.13 | 3/3 / 1,782 / 48.19 | 3/3 / 1,772 / 47.80 |

### Complete serial matrix

Each cell gives completions, median completion ticks, and median simulation seconds. Completion ticks use finished trials. Simulation times include valid trials that reached the tick limit.

#### Standard map

| Assignment | Route planner | 20 vehicles | 60 vehicles | 150 vehicles |
| --- | --- | ---: | ---: | ---: |
| `fifo` | `shortest_path` | 3/3 / 2,518 / 2.49 | 3/3 / 957 / 1.37 | 0/3 / — / 7.31 |
| `fifo` | `traffic_aware` | 3/3 / 2,721 / 3.08 | 3/3 / 994 / 1.92 | 0/3 / — / 83.77 |
| `fifo` | `matrix_routes` | 3/3 / 2,526 / 6.09 | 3/3 / 966 / 4.78 | 3/3 / 902 / 14.80 |
| `fifo` | `passage_time_astar` | 3/3 / 2,595 / 3.40 | 3/3 / 993 / 2.32 | 3/3 / 686 / 4.45 |
| `fifo` | `passage_time_next_road` | 3/3 / 2,566 / 3.14 | 3/3 / 999 / 2.13 | 3/3 / 691 / 4.02 |
| `fifo` | `whca_star` | 3/3 / 2,626 / 9.46 | 3/3 / 991 / 3.81 | 3/3 / 714 / 3.47 |
| `fifo` | `ecbs` | 3/3 / 2,621 / 22.41 | 3/3 / 990 / 95.90 | 3/3 / 714 / 131.04 |
| `fifo` | `pibt` | 3/3 / 2,539 / 2.60 | 3/3 / 985 / 1.52 | 3/3 / 719 / 1.85 |
| `road_greedy` | `shortest_path` | 3/3 / 1,567 / 1.49 | 2/3 / 720 / 1.04 | 0/3 / — / 6.37 |
| `road_greedy` | `traffic_aware` | 3/3 / 1,643 / 1.76 | 3/3 / 722 / 1.52 | 0/3 / — / 70.66 |
| `road_greedy` | `matrix_routes` | 3/3 / 1,558 / 3.13 | 3/3 / 711 / 3.15 | 3/3 / 740 / 8.49 |
| `road_greedy` | `passage_time_astar` | 3/3 / 1,558 / 1.85 | 3/3 / 709 / 1.58 | 3/3 / 595 / 2.70 |
| `road_greedy` | `passage_time_next_road` | 3/3 / 1,568 / 1.77 | 3/3 / 715 / 1.49 | 3/3 / 589 / 2.46 |
| `road_greedy` | `whca_star` | 3/3 / 1,605 / 4.58 | 3/3 / 719 / 2.27 | 3/3 / 611 / 2.47 |
| `road_greedy` | `ecbs` | 3/3 / 1,614 / 15.67 | 3/3 / 727 / 60.85 | 3/3 / 606 / 84.09 |
| `road_greedy` | `pibt` | 3/3 / 1,548 / 1.55 | 3/3 / 710 / 1.11 | 3/3 / 611 / 1.44 |
| `hungarian` | `shortest_path` | 3/3 / 1,555 / 1.49 | 0/3 / — / 3.58 | 0/3 / — / 6.44 |
| `hungarian` | `traffic_aware` | 3/3 / 1,629 / 1.75 | 3/3 / 720 / 1.45 | 0/3 / — / 62.13 |
| `hungarian` | `matrix_routes` | 3/3 / 1,560 / 3.13 | 3/3 / 711 / 3.14 | 3/3 / 725 / 8.34 |
| `hungarian` | `passage_time_astar` | 3/3 / 1,564 / 1.85 | 3/3 / 714 / 1.60 | 3/3 / 624 / 2.79 |
| `hungarian` | `passage_time_next_road` | 3/3 / 1,553 / 1.79 | 3/3 / 708 / 1.47 | 3/3 / 614 / 2.68 |
| `hungarian` | `whca_star` | 3/3 / 1,597 / 4.45 | 3/3 / 721 / 2.29 | 3/3 / 625 / 2.54 |
| `hungarian` | `ecbs` | 3/3 / 1,606 / 15.94 | 3/3 / 731 / 61.14 | 3/3 / 611 / 80.98 |
| `hungarian` | `pibt` | 3/3 / 1,546 / 1.53 | 3/3 / 718 / 1.10 | 3/3 / 623 / 1.44 |

#### Medium map

| Assignment | Route planner | 64 vehicles | 200 vehicles | 450 vehicles |
| --- | --- | ---: | ---: | ---: |
| `fifo` | `shortest_path` | 3/3 / 1,324 / 2.09 | 3/3 / 613 / 1.84 | 0/3 / — / 17.85 |
| `fifo` | `traffic_aware` | 3/3 / 1,426 / 3.08 | 3/3 / 620 / 3.63 | 1/3 / 634 / 348.72 |
| `fifo` | `matrix_routes` | 3/3 / 1,345 / 21.69 | 3/3 / 614 / 25.60 | 3/3 / 618 / 34.48 |
| `fifo` | `passage_time_astar` | 3/3 / 1,334 / 3.89 | 3/3 / 624 / 4.84 | 3/3 / 638 / 8.03 |
| `fifo` | `passage_time_next_road` | 3/3 / 1,327 / 3.40 | 3/3 / 622 / 4.01 | 3/3 / 625 / 6.95 |
| `fifo` | `whca_star` | 3/3 / 1,344 / 11.60 | 3/3 / 620 / 4.83 | 3/3 / 638 / 6.53 |
| `fifo` | `ecbs` | 3/3 / 1,320 / 43.23 | 3/3 / 618 / 139.25 | 3/3 / 646 / 169.24 |
| `fifo` | `pibt` | 3/3 / 1,330 / 2.22 | 3/3 / 610 / 1.93 | 3/3 / 640 / 2.86 |
| `road_greedy` | `shortest_path` | 3/3 / 868 / 1.52 | 1/3 / 515 / 8.43 | 0/3 / — / 17.13 |
| `road_greedy` | `traffic_aware` | 3/3 / 911 / 2.07 | 3/3 / 516 / 2.59 | 3/3 / 613 / 4.82 |
| `road_greedy` | `matrix_routes` | 3/3 / 873 / 14.68 | 3/3 / 505 / 20.33 | 3/3 / 601 / 24.63 |
| `road_greedy` | `passage_time_astar` | 3/3 / 862 / 2.34 | 3/3 / 514 / 3.16 | 3/3 / 609 / 6.08 |
| `road_greedy` | `passage_time_next_road` | 3/3 / 882 / 2.19 | 3/3 / 519 / 2.74 | 3/3 / 600 / 5.23 |
| `road_greedy` | `whca_star` | 3/3 / 867 / 6.20 | 3/3 / 513 / 3.50 | 3/3 / 631 / 6.81 |
| `road_greedy` | `ecbs` | 3/3 / 890 / 37.48 | 3/3 / 518 / 98.78 | 3/3 / 627 / 135.77 |
| `road_greedy` | `pibt` | 3/3 / 857 / 1.63 | 3/3 / 498 / 1.69 | 3/3 / 623 / 2.71 |
| `hungarian` | `shortest_path` | 3/3 / 859 / 1.46 | 2/3 / 522 / 1.58 | 0/3 / — / 16.29 |
| `hungarian` | `traffic_aware` | 3/3 / 931 / 2.06 | 3/3 / 524 / 2.66 | 2/3 / 616 / 5.04 |
| `hungarian` | `matrix_routes` | 3/3 / 858 / 14.49 | 3/3 / 507 / 19.82 | 3/3 / 603 / 26.43 |
| `hungarian` | `passage_time_astar` | 3/3 / 865 / 2.30 | 3/3 / 528 / 3.16 | 3/3 / 599 / 6.14 |
| `hungarian` | `passage_time_next_road` | 3/3 / 862 / 2.11 | 3/3 / 516 / 2.72 | 3/3 / 608 / 5.32 |
| `hungarian` | `whca_star` | 3/3 / 872 / 6.07 | 3/3 / 526 / 3.67 | 3/3 / 625 / 6.41 |
| `hungarian` | `ecbs` | 3/3 / 876 / 37.53 | 3/3 / 512 / 97.84 | 3/3 / 622 / 135.87 |
| `hungarian` | `pibt` | 3/3 / 872 / 1.61 | 3/3 / 516 / 1.70 | 3/3 / 618 / 2.74 |

#### Large map

| Assignment | Route planner | 128 vehicles | 256 vehicles | 512 vehicles |
| --- | --- | ---: | ---: | ---: |
| `fifo` | `shortest_path` | 3/3 / 4,221 / 19.48 | 3/3 / 2,515 / 20.63 | 3/3 / 1,882 / 25.35 |
| `fifo` | `traffic_aware` | 3/3 / 4,250 / 18.46 | 3/3 / 2,572 / 19.83 | 3/3 / 1,847 / 25.34 |
| `fifo` | `matrix_routes` | 3/3 / 4,251 / 154.02 | 3/3 / 2,640 / 167.05 | 3/3 / 1,895 / 196.96 |
| `fifo` | `passage_time_astar` | 3/3 / 4,224 / 52.21 | 3/3 / 2,582 / 57.61 | 3/3 / 1,892 / 69.23 |
| `fifo` | `passage_time_next_road` | 3/3 / 4,205 / 44.30 | 3/3 / 2,534 / 48.45 | 3/3 / 1,899 / 59.13 |
| `fifo` | `whca_star` | 3/3 / 4,229 / 88.44 | 3/3 / 2,523 / 86.84 | 3/3 / 1,877 / 81.37 |
| `fifo` | `ecbs` | 3/3 / 4,124 / 106.86 | 3/3 / 2,561 / 214.57 | 3/3 / 1,888 / 874.18 |
| `fifo` | `pibt` | 3/3 / 4,180 / 25.29 | 3/3 / 2,585 / 24.84 | 3/3 / 1,893 / 29.15 |
| `road_greedy` | `shortest_path` | 3/3 / 2,960 / 16.52 | 3/3 / 2,136 / 18.20 | 3/3 / 1,772 / 22.98 |
| `road_greedy` | `traffic_aware` | 3/3 / 2,907 / 16.27 | 3/3 / 2,128 / 18.11 | 3/3 / 1,868 / 23.50 |
| `road_greedy` | `matrix_routes` | 3/3 / 2,957 / 132.00 | 3/3 / 2,107 / 153.99 | 3/3 / 1,769 / 190.87 |
| `road_greedy` | `passage_time_astar` | 3/3 / 3,026 / 35.43 | 3/3 / 2,132 / 41.61 | 3/3 / 1,761 / 55.39 |
| `road_greedy` | `passage_time_next_road` | 3/3 / 2,960 / 31.29 | 3/3 / 2,136 / 36.38 | 3/3 / 1,782 / 48.19 |
| `road_greedy` | `whca_star` | 3/3 / 2,962 / 64.01 | 3/3 / 2,130 / 66.79 | 3/3 / 1,798 / 70.80 |
| `road_greedy` | `ecbs` | 3/3 / 2,991 / 97.06 | 3/3 / 2,104 / 243.98 | 3/3 / 1,812 / 901.93 |
| `road_greedy` | `pibt` | 3/3 / 2,988 / 24.50 | 3/3 / 2,093 / 25.21 | 3/3 / 1,709 / 29.09 |
| `hungarian` | `shortest_path` | 3/3 / 2,960 / 16.59 | 3/3 / 2,072 / 17.98 | 3/3 / 1,765 / 22.59 |
| `hungarian` | `traffic_aware` | 3/3 / 2,904 / 15.86 | 3/3 / 2,111 / 18.12 | 3/3 / 1,752 / 23.14 |
| `hungarian` | `matrix_routes` | 3/3 / 2,991 / 132.07 | 3/3 / 2,072 / 151.11 | 3/3 / 1,703 / 191.32 |
| `hungarian` | `passage_time_astar` | 3/3 / 2,937 / 35.22 | 3/3 / 2,138 / 41.52 | 3/3 / 1,745 / 55.43 |
| `hungarian` | `passage_time_next_road` | 3/3 / 2,943 / 31.19 | 3/3 / 2,117 / 35.84 | 3/3 / 1,772 / 47.80 |
| `hungarian` | `whca_star` | 3/3 / 2,930 / 63.37 | 3/3 / 2,069 / 65.82 | 3/3 / 1,832 / 71.03 |
| `hungarian` | `ecbs` | 3/3 / 2,934 / 96.83 | 3/3 / 2,081 / 234.16 | 3/3 / 1,817 / 879.06 |
| `hungarian` | `pibt` | 3/3 / 2,926 / 24.35 | 3/3 / 2,069 / 24.85 | 3/3 / 1,797 / 29.87 |

## Completed serial PT runs

The current PT version ran 18 trials serially on the same CPU host used for the historical concurrent matrix below. Each pair shares the scenario configuration, CPU backend, and task fingerprint. All runs use `road_greedy`, 1,000 tasks, and seeds 0, 1, and 2. Both versions finished 18/18. Each cell gives the median over three seeds, from the historical to the current version.

| Scenario | Route planner | Completion ticks | Cumulative wait (vehicle-ticks) | Observed simulation time (s) |
| --- | --- | ---: | ---: | ---: |
| Standard 60 | `passage_time_astar` | 718 → 709 | 3,673 → 3,446 | 1.86 → 1.58 |
| Standard 60 | `passage_time_next_road` | 704 → 715 | 3,516 → 3,570 | 1.45 → 1.49 |
| Standard 150 | `passage_time_astar` | 632 → 595 | 17,372 → 14,334 | 3.84 → 2.70 |
| Standard 150 | `passage_time_next_road` | 614 → 589 | 14,902 → 13,777 | 2.55 → 2.46 |
| Medium 450 | `passage_time_astar` | 609 → 609 | 5,171 → 5,172 | 5.98 → 6.08 |
| Medium 450 | `passage_time_next_road` | 606 → 600 | 5,274 → 5,219 | 5.10 → 5.23 |

Across paired seeds, 12 trials finished earlier, one tied, and five finished later. Total waiting fell by 8.8% and distance by 0.35%. The full-path planner finished earlier on all three standard 150 seeds, with the median falling from 632 to 595 ticks. On the same scenario, one next-road seed finished 43 ticks later. The historical timings come from a concurrent batch of several algorithms. The current timings come from serial runs and cannot isolate changes in algorithm runtime.

## Standard-map MAPF supplement

This batch used CPU on a local macOS arm64 host with six concurrent trial processes. It reused the historical standard map at 20, 60, and 150 vehicles, with the same three allocators, seeds 0, 1, and 2, and 1,000 tasks per trial. The limits were 3,000 ticks and 180 seconds of wall time per trial. All 81 task fingerprints matched their historical standard-map records. Each new planner finished **27/27** trials, for **81/81** overall, with zero timeouts.

Each cell gives the number of completed runs, median completion tick, and median simulation seconds. The historical baseline used a different host. Compare simulation seconds within this batch.

| Allocator | Planner | 20 vehicles | 60 vehicles | 150 vehicles |
| --- | --- | ---: | ---: | ---: |
| `fifo` | `whca_star` | 3/3 / 2,626 / 4.43 | 3/3 / 991 / 2.75 | 3/3 / 714 / 2.95 |
| `fifo` | `ecbs` | 3/3 / 2,621 / 12.91 | 3/3 / 990 / 61.84 | 3/3 / 714 / 88.03 |
| `fifo` | `pibt` | 3/3 / 2,539 / 1.53 | 3/3 / 985 / 1.07 | 3/3 / 719 / 1.51 |
| `road_greedy` | `whca_star` | 3/3 / 1,605 / 3.06 | 3/3 / 719 / 1.86 | 3/3 / 611 / 2.21 |
| `road_greedy` | `ecbs` | 3/3 / 1,614 / 9.96 | 3/3 / 727 / 38.07 | 3/3 / 606 / 52.96 |
| `road_greedy` | `pibt` | 3/3 / 1,548 / 1.10 | 3/3 / 710 / 0.90 | 3/3 / 611 / 1.27 |
| `hungarian` | `whca_star` | 3/3 / 1,597 / 2.79 | 3/3 / 721 / 1.98 | 3/3 / 625 / 1.87 |
| `hungarian` | `ecbs` | 3/3 / 1,606 / 9.47 | 3/3 / 731 / 36.90 | 3/3 / 611 / 55.41 |
| `hungarian` | `pibt` | 3/3 / 1,546 / 1.01 | 3/3 / 718 / 0.89 | 3/3 / 623 / 1.02 |

At 150 vehicles with `road_greedy`, ECBS finished five ticks earlier at the median and used about 42 times as much simulation time as PIBT. PIBT, WHCA*, and ECBS had road congestion rates of 15.25%, 15.69%, and 15.57%, respectively, and fleet wait rates of 13.76%, 14.19%, and 13.84%. The current next-road PT version from the preceding section finished in a median of 589 ticks on the matched workload.

| Planner | Reason for PIBT fallback | 20 vehicles | 60 vehicles | 150 vehicles |
| --- | --- | ---: | ---: | ---: |
| `whca_star` | No feasible window after prior reservations | 13.1% | 84.0% | 82.6% |
| `ecbs` | Conflict-tree expansion limit | 1.7% | 83.0% | 87.9% |

Each fallback share divides total fallback ticks by total simulated ticks across the nine trials at that fleet size. PIBT determined most one-tick actions for both window planners at 60 and 150 vehicles. Per-trial data, congestion and wait summaries, and the runner are in `tmp/mapf-standard-2026-12-10/`.

### Comparison with the existing planners

Each cell gives completed trials and median completion tick across the three allocators. Medians use completed trials. Task seeds and run limits match the historical matrix.

| Planner | 20 vehicles | 60 vehicles | 150 vehicles |
| --- | ---: | ---: | ---: |
| `shortest_path` | 9/9 / 1,567 | 5/9 / 948 | 0/9 / — |
| `traffic_aware` | 9/9 / 1,666 | 9/9 / 722 | 0/9 / — |
| `matrix_routes` | 9/9 / 1,560 | 9/9 / 716 | 9/9 / 747 |
| `passage_time_astar` | 9/9 / 1,584 | 9/9 / 718 | 9/9 / 639 |
| `passage_time_next_road` | 9/9 / 1,574 | 9/9 / 719 | 9/9 / 619 |
| `whca_star` | 9/9 / 1,605 | 9/9 / 724 | 9/9 / 625 |
| `ecbs` | 9/9 / 1,624 | 9/9 / 731 | 9/9 / 620 |
| `pibt` | 9/9 / 1,569 | 9/9 / 722 | 9/9 / 628 |

At 60 vehicles, `matrix_routes`, both PT variants, and all three new planners completed every trial, with median completion ticks ranging from 716 to 731. At 150 vehicles, the same six planners completed every trial. Across all three allocators, `passage_time_next_road` finished at a median of 619 ticks, ECBS at 620, and `matrix_routes` at 747. With `road_greedy`, the current `passage_time_next_road` and `passage_time_astar` finished in 589 and 595 median ticks, respectively, followed by ECBS at 606 and both PIBT and WHCA* at 611. All nine `shortest_path` trials hit the tick limit. Six `traffic_aware` trials timed out and three reached the tick limit.

## Medium-map MAPF and PT comparison

The local macOS arm64 host ran two CPU batches with six concurrent processes each, covering 81 trials for the three MAPF planners and 54 for the two PT variants. The 6×6 map, fleets of 64, 200, and 450 vehicles, three allocators, 1,000 tasks per trial, and seeds 0, 1, and 2 follow the historical matrix. Every trial had a 3,000-tick limit. The wall-clock limit was 180 seconds at 64 and 200 vehicles and 240 seconds at 450. **All 135 trials finished**, and all task fingerprints matched the historical matrix.

With `road_greedy` fixed, each cell gives median completion tick and median simulation seconds over three seeds.

| Planner | 64 vehicles | 200 vehicles | 450 vehicles |
| --- | ---: | ---: | ---: |
| `passage_time_astar` | 862 / 3.25 | 514 / 5.05 | 609 / 7.70 |
| `passage_time_next_road` | 882 / 3.34 | 519 / 4.43 | 600 / 6.77 |
| `pibt` | 857 / 1.40 | 498 / 1.60 | 623 / 2.52 |
| `whca_star` | 867 / 4.71 | 513 / 3.50 | 631 / 5.04 |
| `ecbs` | 890 / 29.91 | 518 / 91.32 | 627 / 117.21 |

At 200 vehicles with `road_greedy`, PIBT finished 16 ticks ahead of the faster PT variant. At 450 vehicles, the faster PT variant for each allocator finished before the fastest MAPF planner for that allocator. With `road_greedy`, next-road PT finished 23 ticks before PIBT and used 6.77 seconds of simulation time against 2.52 seconds for PIBT.

Fallback shares use the total ticks across all nine trials per fleet size. WHCA* fell back to PIBT after reservation conflicts on 31.9%, 69.5%, and 64.0% of ticks at 64, 200, and 450 vehicles. ECBS reached its conflict-tree expansion limit and fell back on 8.0%, 79.6%, and 75.9% of ticks, respectively. The per-allocator results, fleet wait and congestion measures, and runner scripts are in `tmp/mapf-medium-2026-12-10/`.

## Largest-map MAPF and PT comparison

The largest map has a 12×12 layout with shelf length 30 and depth 12. The local macOS arm64 CPU ran 81 MAPF trials with up to six concurrent processes. The comparison uses 54 PT records from the historical matrix. Each configuration had 1,000 tasks and used all three allocators and seeds 0, 1, and 2. The 128-vehicle limit was 5,000 ticks and 480 seconds, following the historical supplemental runs. The 256- and 512-vehicle limits were 3,000 ticks and 240 seconds. All 135 task fingerprints matched the corresponding historical tasks. The batches used different hosts. The comparison below uses completion ticks.

Each cell gives completed runs and median completion tick across all three allocators. The ECBS median uses completed trials.

| Planner | 128 vehicles | 256 vehicles | 512 vehicles |
| --- | ---: | ---: | ---: |
| `passage_time_astar` | 9/9 / 3,054 | 9/9 / 2,139 | 9/9 / 1,774 |
| `passage_time_next_road` | 9/9 / 3,036 | 9/9 / 2,137 | 9/9 / 1,782 |
| `pibt` | 9/9 / 2,988 | 9/9 / 2,153 | 9/9 / 1,801 |
| `whca_star` | 9/9 / 2,962 | 9/9 / 2,136 | 9/9 / 1,832 |
| `ecbs` | 9/9 / 2,991 | 5/9 / 2,081 | 0/9 / — |

With `road_greedy` at 256 vehicles, PIBT finished in 2,093 ticks and the faster PT variant needed 2,098 ticks. At 512 vehicles, PIBT needed 1,709 ticks, and the two PT variants needed 1,770 and 1,782 ticks. With `hungarian` at 512 vehicles, full-path PT finished in 1,745 ticks and PIBT in 1,797 ticks. The allocator changed their order.

All 13 incomplete local MAPF trials were ECBS wall-clock timeouts, four at 256 vehicles and nine at 512. The last progress samples from the 512-vehicle ECBS trials recorded 210–477 completed tasks. WHCA* fell back to PIBT on 11.4%, 33.0%, and 49.9% of ticks at 128, 256, and 512 vehicles. Per-trial results, allocator breakdowns, and the historical PT source are in `tmp/mapf-largest-2026-12-10/`.

## Historical concurrent matrix

In the historical concurrent CPU comparison below, `passage_time_astar` and `passage_time_next_road` each completed **81/81** runs across all maps, fleet sizes, and allocators. With 150 vehicles on the standard map, `hungarian + passage_time_next_road` had the lowest median completion tick, **607**, and `road_greedy + passage_time_next_road` had the lowest median simulation time, **2.55 seconds**. On the large map with 512 vehicles, `hungarian + matrix_routes` completed in **1,703 ticks** with a median runtime of **212.34 seconds**. Scheduling efficiency and compute time measure different outcomes.

The following sections and original tables document the concurrent runs from before the PT fixes.

### 1. Experiment design and metrics

Every run used 1,000 tasks, a release interval of zero, a service time of two ticks, and an assignment interval of one tick. Each combination used seeds 0, 1, and 2, running the real engine in independent subprocesses. Reported task fingerprints matched within each of the 27 scenario-and-seed groups. The runs used CPU and each valid record retained its effective backend.

| Map | Shelf layout | Shelf length × depth | Total road capacity in cells | Vehicles | Tick limit | Wall-time limit |
| --- | --- | --- | ---: | --- | --- | --- |
| Standard | 3 × 3 | 7 × 2 | 216 | 20, 60, 150 | 3,000 | 180 s |
| Medium | 6 × 6 | 7 × 2 | 756 | 64, 200 | 3,000 | 180 s |
| Medium | 6 × 6 | 7 × 2 | 756 | 450 | 3,000 | 240 s |
| Large | 12 × 12 | 30 × 12 | 13,104 | 128 | 3,000, 4,000, or 5,000, see Section 5 | 240 or 480 s |
| Large | 12 × 12 | 30 × 12 | 13,104 | 256, 512 | 3,000 | 240 s |

Fleet size divided by total road capacity is a rough measure of traffic pressure across layouts. It is **69.4%** for standard 150, **59.5%** for medium 450, and **3.9%** for large 512. Vehicles are spread across storage locations, roads, and depots, with uneven road loads. Observed congestion samples individual road directions.

| Metric | Definition |
| --- | --- |
| Completion | All 1,000 tasks finished and every vehicle returned to a depot and left the active grid. |
| Completion rate | Completions divided by attempts, including exhausted tick budgets and wall-time limits. |
| Median completion tick | Median of completed runs only. Where one or two of three trials completed, this describes only that subset. |
| Median simulation time | Median `Engine.run` time across runs returning valid results, including tick advancement and the final snapshot. Initialization such as static junction table construction is separate. Valid results that reached the tick budget are included. |
| Congestion rate | Blocked directed-road ticks divided by all directed-road ticks over valid records. |
| Fleet wait rate | Total waiting counts divided by the sum of configured vehicles × actual ticks over valid records. |
| Wall-time timeout | The subprocess exceeded its batch's wall-time limit. The run has no final simulation metrics and is counted in the completion denominator. |

See the [benchmark documentation](benchmarks.md), [statistics implementation](../tools/_algorithm_bench.py), and [engine completion rule](../framework/backend/cpu/engine.py).

### 2. Completion and reasons for incomplete runs

| Planner | Completed | Tick limit | Wall-time timeout |
| --- | ---: | ---: | ---: |
| `passage_time_next_road` | 81/81 (100%) | 0 | 0 |
| `passage_time_astar` | 81/81 (100%) | 0 | 0 |
| `matrix_routes` | 75/81 (92.6%) | 0 | 6 |
| `traffic_aware` | 69/81 (85.2%) | 3 | 9 |
| `shortest_path` | 56/81 (69.1%) | 25 | 0 |
| **Total** | **362/405 (89.4%)** | **28** | **15** |

| Scenario | Completed | Tick limit | Wall-time timeout | Incomplete combinations |
| --- | ---: | ---: | ---: | --- |
| Standard 20 | 45/45 | 0 | 0 | — |
| Standard 60 | 41/45 | 4 | 0 | `shortest_path` with `road_greedy` or `hungarian` |
| Standard 150 | 27/45 | 12 | 6 | Every `shortest_path` run reached the tick limit. `traffic_aware` reached it 3 times and timed out 6 times |
| Medium 64 | 45/45 | 0 | 0 | — |
| Medium 200 | 42/45 | 3 | 0 | `shortest_path` with `road_greedy` or `hungarian` |
| Medium 450 | 33/45 | 9 | 3 | Every `shortest_path` run reached the tick limit. `traffic_aware` timed out 3 times |
| Large 128 | 45/45 | 0 | 0 | Combined results including targeted reruns |
| Large 256 | 45/45 | 0 | 0 | — |
| Large 512 | 39/45 | 0 | 6 | `matrix_routes` with `fifo` or `road_greedy` |

**Static shortest-path runs stalled for long periods in two dense scenarios.** `shortest_path` finished 0/9 at both standard 150 and medium 450. At tick 3,000, these 18 runs had stalled for 2,489–2,844 consecutive ticks. In standard 60, `hungarian + shortest_path` completed 0/3 and `fifo + shortest_path` 3/3. Completion therefore depends on the interaction of allocator and planner.

**Wall-time timeouts concentrated in different scenarios for two planners.** All six standard-150 runs of `traffic_aware` with `fifo` or `road_greedy` exceeded 180 seconds. Three medium-450 runs exceeded 240 seconds. At large 512, all six `matrix_routes` runs with `fifo` or `road_greedy` exceeded 240 seconds. Timeout records lack final state and stage timing, so they cannot establish stalls or separate candidate generation, scoring, and move diagnosis costs.

### 3. Effect of task assignment

With `passage_time_next_road` fixed, all 81 runs completed. Each cell shows median completion ticks / median simulation seconds.

| Scenario | `fifo` | `road_greedy` | `hungarian` | Best tick reduction versus FIFO |
| --- | ---: | ---: | ---: | ---: |
| Standard 20 | 2,568 / 4.76 | 1,564 / 1.83 | 1,570 / 2.41 | 39.1% |
| Standard 60 | 990 / 2.65 | 704 / 1.45 | 719 / 1.69 | 28.9% |
| Standard 150 | 687 / 7.42 | 614 / 2.55 | 607 / 3.42 | 11.6% |
| Medium 64 | 1,335 / 3.95 | 875 / 2.40 | 859 / 2.09 | 35.7% |
| Medium 200 | 623 / 3.90 | 513 / 2.66 | 513 / 2.67 | 17.7% |
| Medium 450 | 632 / 7.21 | 606 / 5.10 | 600 / 5.54 | 5.1% |
| Large 128 | 4,205 / 55.18 | 2,960 / 44.01 | 2,943 / 42.88 | 30.0% |
| Large 256 | 2,534 / 65.81 | 2,136 / 50.21 | 2,117 / 49.94 | 16.5% |
| Large 512 | 1,899 / 83.41 | 1,782 / 67.92 | 1,772 / 55.09 | 6.7% |

Both distance-based allocators reduced completion ticks in all nine scenarios. The faster allocator reduced ticks versus FIFO by **5.1%–39.1%**. Standard 20 fell from 2,568 to 1,564, and medium 450 fell from 632 to 600. The relative gain shrank as the fleet grew within each of the three map groups. These observations do not isolate empty pickup distance, route overlap, or the tail of the workload.

`hungarian` had fewer median completion ticks in six scenarios and `road_greedy` in two. Both used 513 ticks at medium 200. The largest absolute gap was **19 ticks**. At standard 150, `hungarian` used seven fewer ticks and `road_greedy` saved 0.87 simulation seconds. At large 512, `hungarian` saved both 10 ticks and 12.83 seconds. The choice depends on the scenario and metric. See the [algorithm documentation](algorithms/README.md).

### 4. Planner speed and congestion trade-offs

| Scenario | All three seeds complete, lowest median completion ticks | Ticks | Seconds | All three seeds complete, lowest median simulation time | Ticks | Seconds |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| Standard 20 | `hungarian` + `shortest_path` | 1,555 | 2.26 | `road_greedy` + `shortest_path` | 1,567 | 1.72 |
| Standard 60 | `road_greedy` + `passage_time_next_road` | 704 | 1.45 | `road_greedy` + `passage_time_next_road` | 704 | 1.45 |
| Standard 150 | `hungarian` + `passage_time_next_road` | 607 | 3.42 | `road_greedy` + `passage_time_next_road` | 614 | 2.55 |
| Medium 64 | `hungarian` + `matrix_routes` | 858 | 16.21 | `road_greedy` + `shortest_path` | 868 | 1.51 |
| Medium 200 | `road_greedy` + `matrix_routes` | 505 | 20.04 | `fifo` + `shortest_path` | 613 | 1.90 |
| Medium 450 | `hungarian` + `passage_time_next_road` | 600 | 5.54 | `road_greedy` + `traffic_aware` | 613 | 4.97 |
| Large 128 | `hungarian` + `traffic_aware` | 2,904 | 21.34 | `fifo` + `traffic_aware` | 4,250 | 20.57 |
| Large 256 | `hungarian` + `shortest_path` | 2,072 | 24.02 | `hungarian` + `shortest_path` | 2,072 | 24.02 |
| Large 512 | `hungarian` + `matrix_routes` | 1,703 | 212.34 | `road_greedy` + `shortest_path` | 1,772 | 31.47 |

Ties use the lower value of the other metric. The appendix includes all combinations.

**Passage-time routing reduced waits under dense traffic.** With `road_greedy` on standard 150, `next_road` reduced completion ticks from 740 for `matrix_routes` to 614, a **17.0%** reduction. Median simulation time dropped from 25.01 to 2.55 seconds, congestion from 25.80% to 16.74%, and waiting from 35.06% to 16.14%. At medium 450 with the same allocator, `matrix_routes` used 601 ticks versus 606 for `next_road`, with simulation times of 26.86 and 5.10 seconds respectively. At medium 200 the same pair used 505 and 513 ticks, and 20.04 and 2.66 seconds.

**The next-road version ran faster in most pairings.** Across 27 scenario-and-allocator pairings, `next_road` had lower median simulation time than `astar` in 24 and fewer median completion ticks in 18. The next-road planner reserves one road, while the full-route planner retains information about farther roads. At large 512 with `hungarian`, full-route took 1,745 ticks and 78.87 seconds, and next-road took 1,772 ticks and 55.09 seconds. Both versions used their own defaults, so the comparison does not isolate reservation scope.

**Simple planners remained competitive on the low-congestion large map.** At large 256, `hungarian + shortest_path` and `hungarian + matrix_routes` both took 2,072 ticks, with simulation times of 24.02 and 197.78 seconds. At large 512 with `hungarian`, `matrix_routes` saved 49 ticks (2.8%) over `traffic_aware` and used about 6.7 times its median simulation time. Congestion in every large-map combination with valid results was below 0.10%. Some matrix runs timed out despite low overall observed congestion, making CPU timing and traffic state distinct measurements.

### 5. Large-map 128-vehicle rerun audit

The initial batch gave all 45 configurations 3,000 ticks and 240 seconds. It completed 23. The first targeted rerun gave the remaining 22 configurations 4,000 ticks and 480 seconds, and completed seven. The second reran only the remaining 15 FIFO configurations with 5,000 ticks and 480 seconds, and all completed. The combined results retain one final record per configuration.

| Batch | Trials | Completed | Records retained |
| --- | ---: | ---: | ---: |
| Initial 3,000-tick run | 45 | 23 | 23 |
| Targeted 4,000-tick rerun | 22 | 7 | 7 |
| 5,000-tick FIFO rerun | 15 | 15 | 15 |
| **Combined unique configurations** | **45** | **45** | **45** |

At 4,000 ticks, the 15 FIFO configurations had finished **996–1,000** tasks and all had zero consecutive stalled ticks at exit. Two had finished every task with vehicles still returning. At the higher limit, FIFO completed within **4,120–4,381 ticks**. The original shortfall came from the task tail and return trips taking longer than the budget, distinct from the prolonged stalls in dense scenarios. Report **23/45** under the initial budget and **45/45** after reruns.

### 6. Conclusions and scope

- Both `passage_time` planners completed all tested conditions. Standard 60 and 150 and medium 450 were especially useful for distinguishing dense-traffic completion.
- For lower CPU execution time, choose by scenario. `road_greedy + passage_time_next_road` had the lowest simulation time at standard 60 and 150. At large 256, `hungarian + shortest_path` had the lowest time and shared the lowest completion tick.
- Each configuration has three independent seeds, so completion rates and rankings describe this sample. The results reflect the chosen task generation, parameters, concurrent execution, and CPU environment. Parallel contention affects wall time, particularly near the timeout limit.
- Timing and congestion use valid records, so the statistics for partially completed combinations depend on sample selection. Cross-scenario totals mix tick and wall-time limits. To assess a fixed service budget, use matching limits and task sets and report completion rate, completed tasks, and waiting.

### Data sources and reproduction

The report uses individual records and summaries from `matrix_results_9x15.json`, with `matrix_results.json`, `matrix_supplement_results.json`, `max_std_4000_results.json`, and `max_std_5000_results.json` used to check the merge. Outputs reside in the Git-ignored `tmp/algo-matrix-2026-12-10/` directory. The initial batch named medium 200 `medium_extreme`. The merge renames it `medium_dense` and uses `medium_extreme` for medium 450. All 45 medium-200 records match after the rename.

This command reruns the standard-map 60- and 150-vehicle combinations. For the complete matrix use the map layouts and limits in Section 1 and the targeted reruns in Section 5. The generic command uses the tool's default wall-time limit. A strict reproduction also uses the original batch's limits and concurrency. Each record's `config` gives the effective parameters. See the [benchmark options](benchmarks.md#algorithm-comparisons-and-fleet-limits).

```shell
python -B tools/compare_algorithms.py \
  --assignment fifo road_greedy hungarian \
  --planning shortest_path traffic_aware matrix_routes passage_time_astar passage_time_next_road \
  --vehicles 60 150 --tasks 1000 --seeds 0 1 2 --reps 1 --ticks 3000 --device cpu \
  --output tmp/benchmarks/default-algorithm-matrix.json
```

### Appendix: Complete combination matrix

Each cell reports completion ratio / median completion ticks / median simulation seconds. Completion ticks use the completed subset and times use all valid records. `—` marks unavailable data and `timeout` means all three seeds exceeded the wall-time limit.

#### Standard map

| Assignment | Planner | 20 vehicles | 60 vehicles | 150 vehicles |
| --- | --- | ---: | ---: | ---: |
| `fifo` | `shortest_path` | 3/3 / 2,518 / 7.90 | 3/3 / 957 / 1.70 | 0/3 / — / 22.49 |
| `fifo` | `traffic_aware` | 3/3 / 2,721 / 10.78 | 3/3 / 994 / 2.41 | 0/3 / — / timeout |
| `fifo` | `matrix_routes` | 3/3 / 2,526 / 20.50 | 3/3 / 966 / 12.95 | 3/3 / 902 / 53.26 |
| `fifo` | `passage_time_astar` | 3/3 / 2,581 / 4.89 | 3/3 / 982 / 3.71 | 3/3 / 704 / 10.35 |
| `fifo` | `passage_time_next_road` | 3/3 / 2,568 / 4.76 | 3/3 / 990 / 2.65 | 3/3 / 687 / 7.42 |
| `road_greedy` | `shortest_path` | 3/3 / 1,567 / 1.72 | 2/3 / 720 / 1.46 | 0/3 / — / 18.11 |
| `road_greedy` | `traffic_aware` | 3/3 / 1,643 / 1.94 | 3/3 / 722 / 1.77 | 0/3 / — / timeout |
| `road_greedy` | `matrix_routes` | 3/3 / 1,558 / 5.00 | 3/3 / 711 / 7.06 | 3/3 / 740 / 25.01 |
| `road_greedy` | `passage_time_astar` | 3/3 / 1,573 / 2.01 | 3/3 / 718 / 1.86 | 3/3 / 632 / 3.84 |
| `road_greedy` | `passage_time_next_road` | 3/3 / 1,564 / 1.83 | 3/3 / 704 / 1.45 | 3/3 / 614 / 2.55 |
| `hungarian` | `shortest_path` | 3/3 / 1,555 / 2.26 | 0/3 / — / 6.83 | 0/3 / — / 16.62 |
| `hungarian` | `traffic_aware` | 3/3 / 1,629 / 2.68 | 3/3 / 720 / 2.14 | 0/3 / — / 156.84 |
| `hungarian` | `matrix_routes` | 3/3 / 1,560 / 8.45 | 3/3 / 711 / 8.27 | 3/3 / 725 / 22.28 |
| `hungarian` | `passage_time_astar` | 3/3 / 1,575 / 2.74 | 3/3 / 710 / 2.08 | 3/3 / 625 / 2.70 |
| `hungarian` | `passage_time_next_road` | 3/3 / 1,570 / 2.41 | 3/3 / 719 / 1.69 | 3/3 / 607 / 3.42 |

#### Medium map

| Assignment | Planner | 64 vehicles | 200 vehicles | 450 vehicles |
| --- | --- | ---: | ---: | ---: |
| `fifo` | `shortest_path` | 3/3 / 1,324 / 2.58 | 3/3 / 613 / 1.90 | 0/3 / — / 22.31 |
| `fifo` | `traffic_aware` | 3/3 / 1,426 / 4.27 | 3/3 / 620 / 3.89 | 1/3 / 634 / 9.36 |
| `fifo` | `matrix_routes` | 3/3 / 1,345 / 45.39 | 3/3 / 614 / 25.62 | 3/3 / 618 / 39.66 |
| `fifo` | `passage_time_astar` | 3/3 / 1,333 / 5.02 | 3/3 / 623 / 4.68 | 3/3 / 634 / 9.50 |
| `fifo` | `passage_time_next_road` | 3/3 / 1,335 / 3.95 | 3/3 / 623 / 3.90 | 3/3 / 632 / 7.21 |
| `road_greedy` | `shortest_path` | 3/3 / 868 / 1.51 | 1/3 / 515 / 8.63 | 0/3 / — / 17.83 |
| `road_greedy` | `traffic_aware` | 3/3 / 911 / 2.03 | 3/3 / 516 / 2.61 | 3/3 / 613 / 4.97 |
| `road_greedy` | `matrix_routes` | 3/3 / 873 / 22.18 | 3/3 / 505 / 20.04 | 3/3 / 601 / 26.86 |
| `road_greedy` | `passage_time_astar` | 3/3 / 870 / 2.34 | 3/3 / 529 / 3.10 | 3/3 / 609 / 5.98 |
| `road_greedy` | `passage_time_next_road` | 3/3 / 875 / 2.40 | 3/3 / 513 / 2.66 | 3/3 / 606 / 5.10 |
| `hungarian` | `shortest_path` | 3/3 / 859 / 1.80 | 2/3 / 522 / 1.61 | 0/3 / — / 18.53 |
| `hungarian` | `traffic_aware` | 3/3 / 931 / 2.29 | 3/3 / 524 / 2.65 | 2/3 / 616 / 5.69 |
| `hungarian` | `matrix_routes` | 3/3 / 858 / 16.21 | 3/3 / 507 / 19.29 | 3/3 / 603 / 31.03 |
| `hungarian` | `passage_time_astar` | 3/3 / 865 / 2.27 | 3/3 / 530 / 3.19 | 3/3 / 605 / 6.55 |
| `hungarian` | `passage_time_next_road` | 3/3 / 859 / 2.09 | 3/3 / 513 / 2.67 | 3/3 / 600 / 5.54 |

#### Large map

| Assignment | Planner | 128 vehicles | 256 vehicles | 512 vehicles |
| --- | --- | ---: | ---: | ---: |
| `fifo` | `shortest_path` | 3/3 / 4,221 / 21.78 | 3/3 / 2,515 / 27.03 | 3/3 / 1,882 / 35.11 |
| `fifo` | `traffic_aware` | 3/3 / 4,250 / 20.57 | 3/3 / 2,572 / 24.73 | 3/3 / 1,847 / 33.83 |
| `fifo` | `matrix_routes` | 3/3 / 4,251 / 163.33 | 3/3 / 2,640 / 217.24 | 0/3 / — / timeout |
| `fifo` | `passage_time_astar` | 3/3 / 4,224 / 64.13 | 3/3 / 2,582 / 82.20 | 3/3 / 1,892 / 100.09 |
| `fifo` | `passage_time_next_road` | 3/3 / 4,205 / 55.18 | 3/3 / 2,534 / 65.81 | 3/3 / 1,899 / 83.41 |
| `road_greedy` | `shortest_path` | 3/3 / 2,960 / 22.67 | 3/3 / 2,136 / 24.65 | 3/3 / 1,772 / 31.47 |
| `road_greedy` | `traffic_aware` | 3/3 / 2,907 / 21.96 | 3/3 / 2,128 / 24.29 | 3/3 / 1,868 / 32.77 |
| `road_greedy` | `matrix_routes` | 3/3 / 2,957 / 170.31 | 3/3 / 2,107 / 195.32 | 0/3 / — / timeout |
| `road_greedy` | `passage_time_astar` | 3/3 / 3,054 / 41.79 | 3/3 / 2,098 / 59.05 | 3/3 / 1,770 / 79.73 |
| `road_greedy` | `passage_time_next_road` | 3/3 / 2,960 / 44.01 | 3/3 / 2,136 / 50.21 | 3/3 / 1,782 / 67.92 |
| `hungarian` | `shortest_path` | 3/3 / 2,960 / 21.94 | 3/3 / 2,072 / 24.02 | 3/3 / 1,765 / 31.82 |
| `hungarian` | `traffic_aware` | 3/3 / 2,904 / 21.34 | 3/3 / 2,111 / 24.20 | 3/3 / 1,752 / 31.83 |
| `hungarian` | `matrix_routes` | 3/3 / 2,991 / 172.76 | 3/3 / 2,072 / 197.78 | 3/3 / 1,703 / 212.34 |
| `hungarian` | `passage_time_astar` | 3/3 / 2,978 / 50.18 | 3/3 / 2,138 / 59.33 | 3/3 / 1,745 / 78.87 |
| `hungarian` | `passage_time_next_road` | 3/3 / 2,943 / 42.88 | 3/3 / 2,117 / 49.94 | 3/3 / 1,772 / 55.09 |
