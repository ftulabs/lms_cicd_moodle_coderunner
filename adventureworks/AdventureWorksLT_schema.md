# AdventureWorks LT Database Schema

## Entity Relationship Diagram

```mermaid
erDiagram
    BuildVersion {
        int SystemInformationID PK
        string Database_Version
        datetime VersionDate
        datetime ModifiedDate
    }

    ErrorLog {
        int ErrorLogID PK
        datetime ErrorTime
        string UserName
        int ErrorNumber
        int ErrorSeverity
        int ErrorState
        string ErrorProcedure
        int ErrorLine
        string ErrorMessage
    }

    SalesLT_Address {
        int AddressID PK
        string AddressLine1
        string AddressLine2
        string City
        string StateProvince
        string CountryRegion
        string PostalCode
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_Customer {
        int CustomerID PK
        bool NameStyle
        string Title
        string FirstName
        string MiddleName
        string LastName
        string Suffix
        string CompanyName
        string SalesPerson
        string EmailAddress
        string Phone
        string PasswordHash
        string PasswordSalt
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_ProductCategory {
        int ProductCategoryID PK
        int ParentProductCategoryID FK
        string Name
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_ProductModel {
        int ProductModelID PK
        string Name
        string CatalogDescription
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_ProductDescription {
        int ProductDescriptionID PK
        string Description
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_Product {
        int ProductID PK
        string Name
        string ProductNumber
        string Color
        decimal StandardCost
        decimal ListPrice
        string Size
        decimal Weight
        int ProductCategoryID FK
        int ProductModelID FK
        datetime SellStartDate
        datetime SellEndDate
        datetime DiscontinuedDate
        blob ThumbNailPhoto
        string ThumbnailPhotoFileName
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_SalesOrderHeader {
        int SalesOrderID PK
        int RevisionNumber
        datetime OrderDate
        datetime DueDate
        datetime ShipDate
        int Status
        bool OnlineOrderFlag
        string SalesOrderNumber
        string PurchaseOrderNumber
        string AccountNumber
        int CustomerID FK
        int ShipToAddressID FK
        int BillToAddressID FK
        string ShipMethod
        string CreditCardApprovalCode
        decimal SubTotal
        decimal TaxAmt
        decimal Freight
        decimal TotalDue
        string Comment
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_SalesOrderDetail {
        int SalesOrderID FK
        int SalesOrderDetailID PK
        int OrderQty
        int ProductID FK
        decimal UnitPrice
        decimal UnitPriceDiscount
        decimal LineTotal
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_CustomerAddress {
        int CustomerID FK
        int AddressID FK
        string AddressType
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_ProductModelProductDescription {
        int ProductModelID FK
        int ProductDescriptionID FK
        string Culture
        uuid rowguid
        datetime ModifiedDate
    }

    SalesLT_ProductCategory ||--o{ SalesLT_ProductCategory : "parent"
    SalesLT_ProductCategory ||--o{ SalesLT_Product : "category"
    SalesLT_ProductModel ||--o{ SalesLT_Product : "model"
    SalesLT_ProductModel ||--o{ SalesLT_ProductModelProductDescription : ""
    SalesLT_ProductDescription ||--o{ SalesLT_ProductModelProductDescription : ""
    SalesLT_Customer ||--o{ SalesLT_CustomerAddress : ""
    SalesLT_Address ||--o{ SalesLT_CustomerAddress : ""
    SalesLT_Customer ||--o{ SalesLT_SalesOrderHeader : "orders"
    SalesLT_Address ||--o{ SalesLT_SalesOrderHeader : "shipTo"
    SalesLT_Address ||--o{ SalesLT_SalesOrderHeader : "billTo"
    SalesLT_SalesOrderHeader ||--|{ SalesLT_SalesOrderDetail : "lines"
    SalesLT_Product ||--o{ SalesLT_SalesOrderDetail : "product"
```

## Simplified Diagram (Tables Only)

```mermaid
erDiagram
    BuildVersion
    ErrorLog
    SalesLT_Address
    SalesLT_Customer
    SalesLT_CustomerAddress
    SalesLT_Product
    SalesLT_ProductCategory
    SalesLT_ProductDescription
    SalesLT_ProductModel
    SalesLT_ProductModelProductDescription
    SalesLT_SalesOrderDetail
    SalesLT_SalesOrderHeader

    SalesLT_ProductCategory ||--o{ SalesLT_ProductCategory : "parent"
    SalesLT_ProductCategory ||--o{ SalesLT_Product : "category"
    SalesLT_ProductModel ||--o{ SalesLT_Product : "model"
    SalesLT_ProductModel ||--o{ SalesLT_ProductModelProductDescription : ""
    SalesLT_ProductDescription ||--o{ SalesLT_ProductModelProductDescription : ""
    SalesLT_Customer ||--o{ SalesLT_CustomerAddress : ""
    SalesLT_Address ||--o{ SalesLT_CustomerAddress : ""
    SalesLT_Customer ||--o{ SalesLT_SalesOrderHeader : "orders"
    SalesLT_Address ||--o{ SalesLT_SalesOrderHeader : "shipTo"
    SalesLT_Address ||--o{ SalesLT_SalesOrderHeader : "billTo"
    SalesLT_SalesOrderHeader ||--|{ SalesLT_SalesOrderDetail : "lines"
    SalesLT_Product ||--o{ SalesLT_SalesOrderDetail : "product"
```

## Table Summary

| Table | Rows | Description |
|-------|------|-------------|
| BuildVersion | 1 | Database version info |
| ErrorLog | 0 | Error logging |
| SalesLT_Address | 450 | Customer/shipping addresses |
| SalesLT_Customer | 847 | Customer records |
| SalesLT_CustomerAddress | 417 | Customer-Address junction (many-to-many) |
| SalesLT_Product | 295 | Products |
| SalesLT_ProductCategory | 41 | Product categories (hierarchical) |
| SalesLT_ProductDescription | 762 | Product descriptions |
| SalesLT_ProductModel | 128 | Product models |
| SalesLT_ProductModelProductDescription | 762 | Model-Description junction |
| SalesLT_SalesOrderDetail | 542 | Order line items |
| SalesLT_SalesOrderHeader | 32 | Sales orders |
