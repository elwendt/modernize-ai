# Databricks notebook source
# MAGIC %md 01_environment
# MAGIC
# MAGIC # 01 — Environment Setup
# MAGIC
# MAGIC ## Overview
# MAGIC Project: ModernizeAI
# MAGIC Author: Eric Wendt
# MAGIC Component: Data Engineering
# MAGIC Architecture: Medallion
# MAGIC Data Contract Version: 1.0.0 (Proposed)
# MAGIC
# MAGIC ## Purpose
# MAGIC Inspect and initialize the Databricks environment required
# MAGIC for the ModernizeAI analytical data platform.
# MAGIC
# MAGIC ## Objectives
# MAGIC - Verify Spark availability and version.
# MAGIC - Inspect existing Unity Catalog resources.
# MAGIC - Establish the ModernizeAI catalog.
# MAGIC - Create Bronze, Silver, and Gold schemas.
# MAGIC - Verify access to analytical compute resources.
# MAGIC
# MAGIC ## Dependencies
# MAGIC - Databricks Free Edition
# MAGIC - Serverless compute
# MAGIC - Unity Catalog
# MAGIC
# MAGIC ## Inputs
# MAGIC None.
# MAGIC
# MAGIC ## Expected Outputs
# MAGIC - Accessible Spark session
# MAGIC - ModernizeAI catalog
# MAGIC - Bronze schema
# MAGIC - Silver schema
# MAGIC - Gold schema
# MAGIC
# MAGIC ## Execution Notes
# MAGIC This notebook should be executed before any ingestion
# MAGIC or transformation notebooks.

# COMMAND ----------

print(f"Spark Verion: {spark.version}")
print("Spark Type: ", type(spark))

# COMMAND ----------

# MAGIC %sql
# MAGIC SHOW CATALOGS;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT current_catalog(), current_schema();

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE CATALOG IF NOT EXISTS modernizeai;

# COMMAND ----------

# MAGIC %sql
# MAGIC SHOW CATALOGS;

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE SCHEMA IF NOT EXISTS modernizeai.bronze;
# MAGIC
# MAGIC CREATE SCHEMA IF NOT EXISTS modernizeai.silver;
# MAGIC
# MAGIC CREATE SCHEMA IF NOT EXISTS modernizeai.gold;

# COMMAND ----------

# MAGIC %sql
# MAGIC SHOW SCHEMAS IN modernizeai;
