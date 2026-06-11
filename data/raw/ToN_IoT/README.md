# ToN_IoT Raw CSV Import

Place official/public ToN_IoT processed CSV or Train_Test CSV files here.

Use only CSV files from public ToN_IoT processed datasets or Train_Test datasets:

- Official source page: https://research.unsw.edu.au/projects/toniot-datasets
- Expected local pattern: `data/raw/ToN_IoT/**/*.csv`

Do not place pcap files here for Stage 1B. Pcap processing is explicitly out of scope.

Then run:

```bash
python scripts/import_ton_iot.py --raw_dir data/raw/ToN_IoT --out_dir data/processed/ToN_IoT
```

