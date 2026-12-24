{# Bawaan dbt menghasilkan "public_staging". Di sini cukup "staging". #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name or target.schema }}
{%- endmacro %}
