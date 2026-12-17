# Databricks notebook source
# MAGIC %sql
# MAGIC CREATE VOLUME IF NOT EXISTS modernizeai.bronze.incoming;

# COMMAND ----------

# MAGIC %sql
# MAGIC SHOW VOLUMES IN modernizeai.bronze;

# COMMAND ----------

display(dbutils.fs.ls('/Volumes/modernizeai/bronze/incoming'))