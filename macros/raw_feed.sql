{% macro raw_feed(name) -%}
  {% if target.type == 'snowflake' %}
    {{ source('saas_raw', name) }}
  {% elif target.type == 'duckdb' %}
    read_csv_auto('{{ var("raw_path") }}/{{ name }}.csv', all_varchar = false)
  {% else %}
    {{ exceptions.raise_compiler_error("Unsupported adapter: " ~ target.type) }}
  {% endif %}
{%- endmacro %}
