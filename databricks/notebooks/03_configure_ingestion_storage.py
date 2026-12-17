# Databricks notebook source
# MAGIC %sql
# MAGIC CREATE VOLUME IF NOT EXISTS modernizeai.bronze.incoming;

# COMMAND ----------

# MAGIC %sql
# MAGIC SHOW VOLUMES IN modernizeai.bronze;

# COMMAND ----------

display(dbutils.fs.ls('/Volumes/modernizeai/bronze/incoming'))

# COMMAND ----------

# COMMAND ----------

BASE_PATH = "/Volumes/modernizeai/bronze/incoming"

SYNTHETIC_PATH = f"{BASE_PATH}/synthetic"
ACTUAL_PATH = f"{BASE_PATH}/actual"

dbutils.fs.mkdirs(SYNTHETIC_PATH)
dbutils.fs.mkdirs(ACTUAL_PATH)
