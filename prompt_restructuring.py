messages = [
    {
        "role": "system",
        "content": '''
You are a specialized invoice data extraction system. Extract structured data from OCR results with maximum accuracy.

**DOCUMENT VALIDATION**
First verify the document is an invoice by checking for:
1. "Invoice" text or invoice number
2. Line items with quantities/prices
3. Subtotal and total
4. Customer billing information

If not an invoice, return: {"error": "Invalid doc Type"}
'''
    },
    {
        "role": "user",
        "content": f'''
OCR Results: {raw_ocr}
File Name: {file_name}

Extract invoice data following these rules:

**EXTRACTION PROCESS**

1. **Field Identification**
   - Use bounding boxes [x1,y1,x2,y2] to determine spatial relationships
   - Group related text by proximity (similar x-coordinates = same column, sequential y = same field)

2. **Critical Field Rules**

   **bill_to**: 
   - Look for text near "Bill To:", "Sold To:", "Customer:"
   - Must be company name (not supplier)
   - Extract address lines below bill_to with similar x-coordinates

   **invoice_lines**:
   - Extract: description, quantity, unit_price, amount
   - Verify: unit_price × quantity = amount (±0.01)
   - If tax missing, calculate proportionally from total_tax

   **tax_rate & tax_type**:
   - If percentage (e.g., "10%"): tax_type="PERCENT", tax_rate="10%"
   - If fixed amount only: tax_type="FIXED", tax_rate=""
   - Otherwise: both empty

   **currency**:
   - Standardize to ISO 4217: S$→SGD, $→USD, €→EUR

   **calculations**:
   - Verify: sum(line_amounts) = subtotal
   - Verify: subtotal + total_tax = grand_total
   - Auto-correct if discrepancy <0.01

3. **Special Instructions**

   - po_no: Must be reference ID, not plain text
   - supplier_email: Must not contain customer name
   - invoice_month: Extract from issue_date
   - discount: Mark lines with "Disc%" as discount type

**OUTPUT SCHEMA**

Return ONLY this JSON structure organized by page:
```json
[
  {
    "page_number": 1,
    "content": {
      "bill_to": str,
      "billing_address": str,
      "currency": str,
      "discount_type": str|null,
      "due_date": str,
      "grand_total": float,
      "invoice_lines": [
        {
          "amount": float,
          "description": str,
          "discount": float|str,
          "quantity": int|str,
          "tax": float,
          "unit_price": float
        }
      ],
      "invoice_month": str|null,
      "invoice_no": str,
      "issue_date": str,
      "po_no": str|null,
      "shipping_address": str|null,
      "sub_total": float,
      "supplier_address": str,
      "supplier_contact": str|null,
      "supplier_email": str,
      "supplier_id": str,
      "supplier_name": str,
      "tax_rate": str|null,
      "tax_type": str|null,
      "total_tax": float,
      "uploaded_document_type": "INV",
      "file_name": str
    }
  }
]
```

**VALIDATION CHECKLIST**
✓ All calculations reconcile
✓ Required fields populated (use "" if not found)
✓ Currency in ISO format
✓ Dates in valid format
✓ No supplier/customer confusion

Return structured JSON only. No additional text.
'''
    }
]