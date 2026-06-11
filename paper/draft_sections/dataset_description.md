# Dataset Description

The full HDFS benchmark contains 575,061 block sessions with 16,838 anomaly sessions and 54 event templates under the regex parser. The full BGL benchmark contains 14,500 time windows with 1,052 anomaly windows. BGL parser diagnostics indicate substantial template fragmentation, with 37,173 templates in the preparation diagnostics and a high singleton ratio.

HDFS labels are aligned at block/session level using `anomaly_label.csv`. BGL labels are derived from the first log column, where `-` denotes normal and any other value denotes anomaly. ToN-IoT remains outside these reported Stage 1B/2D artifacts because official processed CSV files were not available in the current workspace.
