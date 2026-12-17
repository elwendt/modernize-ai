# Databricks notebook source
# MAGIC %md
# MAGIC purpose, contract version, batch path, dependencies and outputs

# COMMAND ----------

# MAGIC %md
# MAGIC # 04 — Ingest JSON into Bronze
# MAGIC
# MAGIC ## Purpose
# MAGIC
# MAGIC Ingest structured application inventory, modernization assessment, and static analysis finding records into the ModernizeAI Bronze Delta tables.
# MAGIC
# MAGIC ## Data Contract
# MAGIC
# MAGIC The ingestion process uses explicit PySpark schemas to enforce the expected structure and data types of incoming JSON records.
# MAGIC
# MAGIC ## Input Data
# MAGIC
# MAGIC Unity Catalog volume:
# MAGIC
# MAGIC `/Volumes/modernizeai/bronze/incoming`
# MAGIC
# MAGIC Input files:
# MAGIC
# MAGIC - `applications.json`
# MAGIC - `assessments.json`
# MAGIC - `findings.json`
# MAGIC
# MAGIC ## Dependencies
# MAGIC
# MAGIC - Unity Catalog catalog: `modernizeai`
# MAGIC - Schema: `bronze`
# MAGIC - Configured ingestion volume
# MAGIC - Existing Bronze Delta tables
# MAGIC - PySpark
# MAGIC - Delta Lake
# MAGIC
# MAGIC ## Validation
# MAGIC
# MAGIC The ingestion pipeline validates:
# MAGIC
# MAGIC - Required fields
# MAGIC - Unique record identifiers
# MAGIC - Controlled enumeration values
# MAGIC - Referential integrity
# MAGIC - Consistency with existing records
# MAGIC - Expected record counts for the initial synthetic fixture
# MAGIC
# MAGIC ## Ingestion Strategy
# MAGIC
# MAGIC Insert-only Delta MERGE operations support idempotent ingestion. Existing records with identical identifiers and content are not duplicated. Records that reuse existing identifiers with conflicting content are rejected during validation.
# MAGIC
# MAGIC ## Outputs
# MAGIC
# MAGIC - `modernizeai.bronze.applications`
# MAGIC - `modernizeai.bronze.assessments`
# MAGIC - `modernizeai.bronze.findings`

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    ArrayType,
    IntegerType,
    TimestampType
)
from functools import reduce
import operator
from delta.tables import DeltaTable

# Configuration
CATALOG = "modernizeai"
SCHEMA = "bronze"

VOLUME_PATH = f"/Volumes/{CATALOG}/{SCHEMA}/incoming"

SYNTHETIC_PATH = f"{VOLUME_PATH}/synthetic"
ACTUAL_PATH = f"{VOLUME_PATH}/actual"

INGESTION_MODE = "synthetic"

if INGESTION_MODE == "synthetic":
    BATCH_PATH = SYNTHETIC_PATH
elif INGESTION_MODE == "actual":
    BATCH_PATH = ACTUAL_PATH
else:
    raise ValueError(
        f"Unsupported ingestion mode: {INGESTION_MODE}"
    )

spark.conf.set("spark.sql.session.timeZone", "UTC")

print(f"Ingestion mode: {INGESTION_MODE}")
print(f"Batch path: {BATCH_PATH}")

def s(name, nullable=False):
    return StructField(name, StringType(), nullable)

application_schema = StructType([
    s('application_id'), s('application_name'), s('department'),
    StructField('technology_stack', ArrayType(StringType(), False), False),
    s('business_criticality'), s('lifecycle_status')
])
assessment_schema = StructType([
    s('assessment_id'), s('application_id'),
    StructField('assessment_timestamp', TimestampType(), False),
    s('analyzer_version'), s('assessment_status')
])
finding_schema = StructType([
    s('finding_id'), s('assessment_id'), s('application_id'),
    s('category'), s('finding_type'), s('severity'), s('confidence'),
    s('source_file', True), StructField('line_number', IntegerType(), True),
    s('description'), s('detection_method'),
    StructField('detected_at', TimestampType(), False)
])
schemas = {'applications': application_schema, 'assessments': assessment_schema,
           'findings': finding_schema}
keys = {'applications': 'application_id', 'assessments': 'assessment_id',
        'findings': 'finding_id'}
frames = {
    name: (
        spark.read
        .schema(schema)
        .option("multiLine", True)
        .option("mode", "FAILFAST")
        .json(f"{BATCH_PATH}/{name}.json")
    )
    for name, schema in schemas.items()
}
for name, df in frames.items():
    print(name, df.count())
    df.printSchema()
    display(df)

# COMMAND ----------

def require_empty(df, message):
    if df.limit(1).count():
        display(df.limit(20))
        raise ValueError(message)

for name, df in frames.items():
    required = [f.name for f in schemas[name] if not f.nullable]
    require_empty(df.filter(reduce(operator.or_, [F.col(c).isNull() for c in required])),
                  f'{name}: missing required values')
    key = keys[name]
    require_empty(df.groupBy(key).count().filter(F.col('count') > 1),
                  f'{name}: duplicate identifiers')
    require_empty(df.filter(F.trim(F.col(key)) == ''), f'{name}: blank ID')

# Initial synthetic fixture only; omit for actual assessment batches.
# Validate expected counts for the initial synthetic fixture.
if INGESTION_MODE == "synthetic":

    expected_counts = {
        "applications": 5,
        "assessments": 10,
        "findings": 50
    }

    for name, expected in expected_counts.items():
        actual = frames[name].count()

        if actual != expected:
            raise ValueError(
                f"{name}: expected {expected} records, "
                f"received {actual}"
            )

        print(f"{name}: fixture count validated ({actual})")

# COMMAND ----------

enums = {
    'applications': {'business_criticality': ['CRITICAL','HIGH','MEDIUM','LOW'],
                     'lifecycle_status': ['ACTIVE','MAINTENANCE','DEPRECATED','RETIRED']},
    'assessments': {'assessment_status': ['PENDING','RUNNING','COMPLETED','FAILED']},
    'findings': {'severity': ['CRITICAL','HIGH','MEDIUM','LOW','INFO'],
                 'confidence': ['HIGH','MEDIUM','LOW'],
                 'category': ['SECURITY','ARCHITECTURE','DEPENDENCY','DATABASE','MAINTAINABILITY']}
}
for name, fields in enums.items():
    for col, allowed in fields.items():
        require_empty(frames[name].filter(F.col(col).isNull() | ~F.col(col).isin(allowed)),
                      f'{name}: invalid {col}')

# COMMAND ----------

def target(name):
    return spark.table(f'{CATALOG}.{SCHEMA}.{name}')

app_ids = target('applications').select('application_id').unionByName(
    frames['applications'].select('application_id')).distinct()
assessment_ids = target('assessments').select('assessment_id','application_id').unionByName(
    frames['assessments'].select('assessment_id','application_id')).distinct()
require_empty(frames['assessments'].join(app_ids, 'application_id', 'left_anti'),
              'Orphan assessments')
require_empty(frames['findings'].join(assessment_ids, ['assessment_id','application_id'], 'left_anti'),
              'Orphan or inconsistent findings')

# COMMAND ----------

for name, df in frames.items():
    key = keys[name]
    existing = target(name).select(*df.columns)
    require_empty(existing.groupBy(key).count().filter(F.col('count') > 1),
                  f'{name}: existing duplicate IDs')
    joined = df.alias('s').join(existing.alias('t'), key)
    differences = [~F.col(f's.{c}').eqNullSafe(F.col(f't.{c}')) for c in df.columns if c != key]
    require_empty(joined.filter(reduce(operator.or_, differences)),
                  f'{name}: same ID with different content')

# COMMAND ----------

# COMMAND ----------

from delta.tables import DeltaTable

for name, df in frames.items():
    key = keys[name]
    table_name = f"{CATALOG}.{SCHEMA}.{name}"

    delta_table = DeltaTable.forName(spark, table_name)

    (
        delta_table.alias("t")
        .merge(
            df.alias("s"),
            f"t.{key} = s.{key}"
        )
        .whenNotMatchedInsertAll()
        .execute()
    )

    print(f"Ingestion completed: {table_name}")

# COMMAND ----------

# COMMAND ----------

for name, df in frames.items():
    key = keys[name]
    table_name = f"{CATALOG}.{SCHEMA}.{name}"

    target_df = spark.table(table_name)

    missing_records = df.select(key).join(
        target_df.select(key),
        key,
        "left_anti"
    )

    require_empty(
        missing_records,
        f"{name}: records missing after ingestion"
    )

    print(f"Table: {table_name}")
    print(f"Incoming records: {df.count()}")
    print(f"Total persisted records: {target_df.count()}")

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE HISTORY modernizeai.bronze.findings
# MAGIC
