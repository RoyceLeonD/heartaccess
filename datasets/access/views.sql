-- Start DuckDB in the root of the assembled private research snapshot.
CREATE OR REPLACE VIEW parcel_trips AS
 SELECT * FROM read_parquet('parcels/state=*/source=*/part-*.parquet', hive_partitioning=false) AS origin
 JOIN read_parquet('access/parcels/state=*/source=*/part-*.parquet', hive_partitioning=false) AS routes
 USING (state, source_id, feature_id);
CREATE OR REPLACE VIEW block_trips AS
 SELECT * FROM read_parquet('housing/state=*/part-*.parquet', hive_partitioning=false) AS origin
 JOIN read_parquet('access/housing/state=*/part-*.parquet', hive_partitioning=false) AS routes
 USING (state, block_id);
CREATE OR REPLACE VIEW grid_trips AS
 SELECT * FROM read_parquet('access/grid/state=*/part-*.parquet', hive_partitioning=false) AS origin
 JOIN block_trips USING (state, block_id, zcta);
