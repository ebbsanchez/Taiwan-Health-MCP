# 驗證與測試

本專案提供 FHIR 輸出的基礎驗證流程，建議在生產使用前再加上完整 FHIR 驗證工具。

## 建議驗證流程

1. 先用專案內建方法產出 FHIR JSON
2. 進行必要欄位檢查
3. 於整合階段導入外部 FHIR Validator 進行完整規則驗證

## 相關文件

- [FHIR Services API](../api/fhir-services.md)
- [測試指南](../development/testing.md)
- [FHIR 相關 FAQ](../faq/fhir.md)
