# Databricks notebook source
# MAGIC %md
# MAGIC purpose, contract version, batch path, dependencies and outputs

# COMMAND ----------

BASE_PATH = "/Volumes/modernizeai/bronze/incoming"

SYNTHETIC_PATH = f"{BASE_PATH}/synthetic"
ACTUAL_PATH = f"{BASE_PATH}/actual"

dbutils.fs.mkdirs(SYNTHETIC_PATH)
dbutils.fs.mkdirs(ACTUAL_PATH)

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType, ArrayType, IntegerType, TimestampType
from functools import reduce
import operator

CATALOG = 'modernizeai'
SCHEMA = 'bronze'
BASE_PATH = '/Volumes/modernizeai/bronze/incoming/synthetic'
spark.conf.set('spark.sql.session.timeZone', 'UTC')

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
frames = {name: spark.read.schema(schema).option('multiLine', True)
          .option('mode', 'FAILFAST').json(f'{BASE_PATH}/{name}.json')
          for name, schema in schemas.items()}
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
for name, expected in {'applications': 5, 'assessments': 10, 'findings': 50}.items():
    if frames[name].count() != expected:
        raise ValueError(f'{name}: unexpected fixture count')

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

# MAGIC %sql
# MAGIC DESCRIBE HISTORY modernizeai.bronze.findings
# MAGIC