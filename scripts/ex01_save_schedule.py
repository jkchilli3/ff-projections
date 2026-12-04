
import nflreadpy as nfl
from databricks.connect import DatabricksSession

# 1. Load the 2026 schedule with nflreadpy
sched = nfl.load_schedules(2026)
print(f"polars: {sched.shape}")

# 2. Convert from Polars to pandas
sched_pd = sched.to_pandas()
print(f"pandas: {sched_pd.shape}")

# 3. Create a Spark session connected to Databricks serverless
spark = DatabricksSession.builder.serverless().getOrCreate()

# 4. Turn the pandas DataFrame into a Spark DataFrame
sched_sdf = spark.createDataFrame(sched_pd)

# 5. Save it as workspace.ff.raw_schedules (overwrite if it exists)
sched_sdf.write.mode("overwrite").saveAsTable("workspace.ff.raw_schedules")

# 6. Print the row count
print(f"table rows: {spark.read.table("workspace.ff.raw_schedules").count()}")