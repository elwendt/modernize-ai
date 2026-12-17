# Databricks notebook source
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    ArrayType
)

application_schema = StructType([
    StructField("application_id", StringType(), False),
    StructField("application_name", StringType(), False),
    StructField("department", StringType(), False),
    StructField(
        "technology_stack",
        ArrayType(StringType()),
        False
    ),
    StructField("business_criticality", StringType(), False),
    StructField("lifecycle_status", StringType(), False)
])

# COMMAND ----------

applications = [
    (
        "APP-001",
        "Inventory Management System",
        "Operations",
        ["Python", "Tkinter", "SQLite"],
        "HIGH",
        "ACTIVE"
    ),
    (
        "APP-002",
        "Permit Management System",
        "Planning",
        ["ASP.NET", "SQL Server"],
        "CRITICAL",
        "MAINTENANCE"
    ),
    (
        "APP-003",
        "Transportation Reporting System",
        "Transportation",
        ["SQL Server", "SSRS"],
        "HIGH",
        "ACTIVE"
    ),
    (
        "APP-004",
        "Employee Directory",
        "Human Resources",
        ["PHP", "MySQL"],
        "MEDIUM",
        "DEPRECATED"
    ),
    (
        "APP-005",
        "Project Tracking System",
        "Administration",
        ["Microsoft Access", "VBA"],
        "HIGH",
        "DEPRECATED"
    )
]

# COMMAND ----------

applications_df = spark.createDataFrame(
    applications,
    schema=application_schema
)

# COMMAND ----------

display(applications_df)

# COMMAND ----------

applications_df.printSchema()

# COMMAND ----------

applications_df.count()

# COMMAND ----------

from pyspark.sql import functions as F

high_priority_apps = applications_df.filter(
    F.col("business_criticality").isin(
        "HIGH",
        "CRITICAL"
    )
)

display(high_priority_apps)

# COMMAND ----------

(
    applications_df.write
    .format("delta")
    .mode("error")
    .saveAsTable("modernizeai.bronze.applications")
)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT *
# MAGIC FROM modernizeai.bronze.applications;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC     business_criticality,
# MAGIC     COUNT(*) AS application_count
# MAGIC FROM modernizeai.bronze.applications
# MAGIC GROUP BY business_criticality;

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE TABLE modernizeai.bronze.applications;

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE DETAIL modernizeai.bronze.applications;

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE HISTORY modernizeai.bronze.applications;

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE TABLE IF NOT EXISTS modernizeai.bronze.assessments (
# MAGIC     assessment_id STRING NOT NULL,
# MAGIC     application_id STRING NOT NULL,
# MAGIC     assessment_timestamp TIMESTAMP NOT NULL,
# MAGIC     analyzer_version STRING NOT NULL,
# MAGIC     assessment_status STRING NOT NULL
# MAGIC )
# MAGIC USING DELTA;

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE TABLE IF NOT EXISTS modernizeai.bronze.findings (
# MAGIC     finding_id STRING NOT NULL,
# MAGIC     assessment_id STRING NOT NULL,
# MAGIC     application_id STRING NOT NULL,
# MAGIC     category STRING NOT NULL,
# MAGIC     finding_type STRING NOT NULL,
# MAGIC     severity STRING NOT NULL,
# MAGIC     confidence STRING NOT NULL,
# MAGIC     source_file STRING,
# MAGIC     line_number INT,
# MAGIC     description STRING NOT NULL,
# MAGIC     detection_method STRING NOT NULL,
# MAGIC     detected_at TIMESTAMP NOT NULL
# MAGIC )
# MAGIC USING DELTA;

# COMMAND ----------

# MAGIC %sql
# MAGIC SHOW TABLES IN modernizeai.bronze;

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE DETAIL modernizeai.bronze.applications;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT COUNT(*) AS application_count
# MAGIC FROM modernizeai.bronze.applications;

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE TABLE modernizeai.bronze.findings;

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE HISTORY modernizeai.bronze.applications;
