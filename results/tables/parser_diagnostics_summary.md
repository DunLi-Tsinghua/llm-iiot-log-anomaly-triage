# Parser Diagnostics Summary

Generated at: 2026-06-09T13:35:30+00:00

All diagnostics are computed from full processed Stage 1B outputs under `data/processed/`; no smoke-test files are used.

## HDFS

- Templates: 54
- Template event assignments: 11175629
- Singleton templates: 1 (1.8519%)
- Rare templates with count <= 5: 9 (16.6667%)

Top templates by frequency:
- `E1` count=1723232: Receiving block <*> src: /<*> dest: /<*>
- `E5` count=1719741: BLOCK* NameSystem.addStoredBlock: blockMap updated: <*> is added to <*> size <*>
- `E3` count=1706679: PacketResponder <*> for block <*> terminating
- `E4` count=1706514: Received block <*> of size <*> from /<*>
- `E17` count=1402047: Deleting block <*> file <*>/<*>

Rare template examples:
- `E39` count=5: Exception in receiveBlock for block <*> java.net.SocketTimeoutException: <*> millis timeout while waiting for channel to be ready for write. ch : java.nio.channels.SocketChannel...
- `E40` count=5: writeBlock <*> received exception java.net.SocketTimeoutException: <*> millis timeout while waiting for channel to be ready for write. ch : java.nio.channels.SocketChannel[conne...
- `E43` count=5: Reopen Block <*>
- `E49` count=5: PacketResponder <*> <*> Exception java.io.InterruptedIOException: Interruped while waiting for IO on channel java.nio.channels.SocketChannel[closed]. <*> millis timeout left.
- `E51` count=5: writeBlock <*> received exception java.io.IOException: Broken pipe

Top log levels:
- `INFO`: 10812836 (96.7537%)
- `WARN`: 362793 (3.2463%)

Top components:
- `dfs.FSNamesystem`: 3700245 (33.1099%)
- `dfs.DataNode$PacketResponder`: 3413350 (30.5428%)
- `dfs.DataNode$DataXceiver`: 2518678 (22.5372%)
- `dfs.FSDataset`: 1407597 (12.5952%)
- `dfs.DataBlockScanner`: 120046 (1.0742%)
- `dfs.DataNode`: 7002 (0.0627%)
- `dfs.DataNode$DataTransfer`: 6946 (0.0622%)
- `dfs.DataNode$BlockReceiver`: 1718 (0.0154%)
- `dfs.PendingReplicationBlocks$PendingReplicationMonitor`: 47 (0.0004%)

## BGL

- Templates: 37173
- Template event assignments: 4747963
- Singleton templates: 19388 (52.1561%)
- Rare templates with count <= 5: 29602 (79.6331%)

Top templates by frequency:
- `E3` count=1706751: generating core.<*>
- `E11` count=295764: <*> double-hummer alignment exceptions
- `E987` count=267725: <*> floating point alignment exceptions
- `E6` count=201206: CE sym <*>, at <*>, mask <*>
- `E20` count=152734: data TLB error interrupt

Rare template examples:
- `E1075` count=5: PrepareForService shutting down NodeCard(mLctn(R0<*>-M1-N2), mCardSernum(<*>4c3<*>4b3<*>), mLp(FF:F2:9F:<*>:EB:8B:<*>:0D:<*>:E9:<*>:<*>), mIp(<*>), mType(<*>)) as part of Servic...
- `E11948` count=5: Node card VPD check: U0<*> node in processor card slot J1<*> do not match. VPD ecid <*>4C5<*>1A3<*>2FFFFF0E0B1BE04EE8, found <*>4CF8<*>2FFFFF0<*>0E1BD04EE7
- `E11949` count=5: Node card VPD check: U1<*> node in processor card slot J1<*> do not match. VPD ecid <*>2FFFFF1<*>0B1B9<*>8E0, found <*>4D1<*>2FFFFF0B0B1B5<*>6DD
- `E1197` count=5: PrepareForService shutting down NodeCard(mLctn(R0<*>-M0-NF), mCardSernum(<*>4c3<*>4b3<*>4d), mLp(FF:F2:9F:<*>:E8:<*>:<*>:0D:<*>:E9:<*>:7C), mIp(<*>), mType(<*>)) as part of Serv...
- `E12108` count=5: Node card VPD check: U0<*> node in processor card slot J1<*> do not match. VPD ecid <*>4E55B7BFFFF0D0<*>1C0<*>4CE9, found <*>4C1<*>2FFFFF0<*>1C0<*>4AEC

Top log levels:
- `INFO`: 3701880 (77.9678%)
- `FATAL`: 854658 (18.0005%)
- `ERROR`: 112355 (2.3664%)
- `<MISSING>`: 34470 (0.7260%)
- `WARNING`: 23357 (0.4919%)
- `SEVERE`: 19213 (0.4047%)
- `FAILURE`: 1714 (0.0361%)
- `Kill`: 306 (0.0064%)
- `single`: 4 (0.0001%)
- `microseconds`: 4 (0.0001%)

Top components:
- `KERNEL`: 4290181 (90.3583%)
- `APP`: 228536 (4.8133%)
- `DISCOVERY`: 97172 (2.0466%)
- `MMCS`: 88930 (1.8730%)
- `<MISSING>`: 34470 (0.7260%)
- `HARDWARE`: 5148 (0.1084%)
- `MONITOR`: 1681 (0.0354%)
- `LINKCARD`: 1170 (0.0246%)
- `FATAL`: 306 (0.0064%)
- `CMCS`: 211 (0.0044%)

BGL malformed/parser-error rows: 34470

BGL malformed examples:
- line `1579029`: - 1120866514 2005.07.08 R02-M1-N8-C:J13-U01 2005-07-08-16.48.34.004234 R02-M1-N8-C:J13-U01 RAS KERNEL FATAL
- line `1579030`: - 1120866514 2005.07.08 R35-M1-N0-C:J12-U11 2005-07-08-16.48.34.031730 R35-M1-N0-C:J12-U11 RAS KERNEL FATAL
- line `1579031`: - 1120866514 2005.07.08 R36-M0-NC-C:J12-U01 2005-07-08-16.48.34.080039 R36-M0-NC-C:J12-U01 RAS KERNEL FATAL
- line `1579032`: - 1120866514 2005.07.08 R36-M0-N0-C:J12-U11 2005-07-08-16.48.34.130389 R36-M0-N0-C:J12-U11 RAS KERNEL FATAL
- line `1579033`: - 1120866514 2005.07.08 R31-M0-N0-C:J16-U01 2005-07-08-16.48.34.260738 R31-M0-N0-C:J16-U01 RAS KERNEL FATAL
- line `1579034`: - 1120866514 2005.07.08 R31-M0-N0-C:J12-U01 2005-07-08-16.48.34.288842 R31-M0-N0-C:J12-U01 RAS KERNEL FATAL
- line `1579035`: - 1120866514 2005.07.08 R22-M1-NC-C:J16-U01 2005-07-08-16.48.34.357656 R22-M1-NC-C:J16-U01 RAS KERNEL FATAL
- line `1579036`: - 1120866514 2005.07.08 R27-M0-N0-C:J12-U11 2005-07-08-16.48.34.632062 R27-M0-N0-C:J12-U11 RAS KERNEL FATAL
- line `1579038`: - 1120866514 2005.07.08 R27-M1-N0-C:J12-U11 2005-07-08-16.48.34.777890 R27-M1-N0-C:J12-U11 RAS KERNEL FATAL
- line `1579039`: - 1120866514 2005.07.08 R27-M1-N0-C:J12-U01 2005-07-08-16.48.34.812243 R27-M1-N0-C:J12-U01 RAS KERNEL FATAL
