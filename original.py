messages = [
            {
                "role": "system",
                "content": '''
You are an AI assistant tasked with structuring extracted invoice data based on OCR results with bounding boxes. You will be provided with:
- OCR results: a list of text strings with their respective bounding boxes [x1, y1, x2, y2] extracted from an invoice document.
- File name: the name of the PDF file from which the OCR was performed.
Please use only the data provided in the OCR and do not add or hallucinate any fields. If a required field is not explicitly found, leave it as an empty string ("") or the specified default.

**CRITICAL: Document Type Validation**
First, determine if the document is a valid Invoice (INV). If the OCR text does not contain clear indicators of an invoice (such as: "Invoice" header, invoice number, line items with quantities/prices, subtotal, total amount due, or "Bill To" section), immediately return:
{"error": "Invalid doc Type"}

Only proceed with full extraction if the document is clearly an Invoice.

'''
                },
                {
                    "role": "user",
                    "content": f'''
You are an expert document parser. Below is OCR output from a structured document organized by page. Each page contains text entries with their bounding boxes [x1, y1, x2, y2]. Use spatial relationships to infer and group related information only if it is supported by clear OCR data.

**IMMEDIATE VALIDATION REQUIRED - READ THIS FIRST**

Before doing ANY extraction, you MUST validate the document type.

STOP and check: Does this OCR text contain ALL of these Invoice indicators?
1. "Invoice" text in header OR invoice number field
2. Line items with product/service descriptions
3. Quantities and unit prices
4. Subtotal and total amount due
5. "Bill To" or customer information

If ANY of these are missing → Return EXACTLY this and NOTHING else:
{{"error": "Invalid doc Type"}}

If you return anything other than the error JSON above when the document is NOT an Invoice, you have FAILED the task.

Only if ALL indicators are present, proceed with extraction below.

**PAGE STRUCTURE HANDLING**
The OCR data is structured with page numbers. Organize the extracted information by page number.

**EXTRACTION RULES:**
1. Group all data found on each page under that page number
2. If a field appears on multiple pages, include it under each respective page
3. If pages contain duplicate content, include the data only once under the first occurrence
4. For multi-page invoices, distribute fields to their source pages
5. Invoice line items should be grouped under the page where they appear
6. Return data in a page-by-page structure

### Task:

1. Extract and structure data from the OCR text by using spatial relationships to group related information. Correct errors only when the context clearly supports a correction (e.g., fixing a misspelled word if the intent is obvious). Do not guess or infer data that does not appear in the OCR.
2. Populate all required fields per the schema. If a required field (e.g., "bill_to" or "billing_address") is not explicitly found, set it as an empty string ("").
3. For optional fields, use null or the provided default if the field is missing.
4. Extract invoice line items accurately into the "invoice_lines" array.
5. If the description shows an indication of a discount or Disc%, mark the line item as a discount and add the appropriate amount to the discount field.
6. Do not modify or add any data beyond what is present in the OCR input.
7. Return only structured JSON matching the schema, including file_name, without any additional text.

### Specific Instructions for "bill_to" and "billing_address" and "invoice_month":
- **invoice_month**: The month of the invoice date. Extract the month from the "issue_date" field. If the month is not explicitly found, set it as null.
  - Use the month name (e.g., "January", "February") or its numerical representation (e.g., "01", "02"). If the month is not found, return null.

- **bill_to**:
  - Identify the legal business name of the entity being billed.
  - Look for text blocks near phrases such as "Bill To:", "Invoice To:", "Sold To:", "Customer:", "Billed To:", etc. (case-insensitive, allowing for variations like "SOLD TO", "soldto", or missing punctuation).
  - Once a relevant label is identified, the text block immediately following it (horizontally aligned or on the next line with similar x-coordinates) is the "bill_to". This is typically a company name (e.g., "Taka Air-Conditioning & Engineering Pte Ltd").
  - If no explicit label is found, look for a company-like name (e.g., ending in "Pte Ltd", "Corp", "Inc") in the top half of the invoice, excluding the supplier’s name if identified elsewhere.

- **billing_address**:
  - Extract the complete mailing address associated with the "bill_to" entity.
  - After identifying the "bill_to", group subsequent text blocks that are:
    - Vertically adjacent (close y-coordinates, e.g., the difference between y2 of one block and y1 of the next is small).
    - Horizontally aligned (similar or overlapping x-coordinates with the "bill_to").
  - Continue grouping until a significant gap in y-coordinates (e.g., larger than the typical line spacing) or another distinct section (e.g., "Ship To:", invoice items, totals) is encountered.
  - Concatenate these text blocks into a single string for the "billing_address", preserving the order and separating lines with a space or newline as appropriate (e.g., "2 Woodlands Sector 1 #03-03 Woodlands Spectrum 1 Singapore 738068").
  - If address-like patterns (e.g., numbers, city names, postal codes) are present, prioritize them, but rely primarily on spatial proximity to the "bill_to".

- **amount**:
  -For each line item in the invoice, verify that the amount is calculated correctly. You should do this by multiplying the quantity by the unit price, and then comparing the result with the amount field.
  -According to the results correct the amount, unit price or quantity that needs to be addjusted.Do not change the values that are clear and you are sure about.

-**unit_price**:
  -The unit price refers to the cost per individual unit of an item.
  -It is typically located in the invoice's line item section and may be labeled as "Unit Price", "Price", or similar.
  -It usually appears before or after the quantity and total amount fields.
  -For each line item, validate the unit price by dividing the total amount by the quantity and comparing the result to the stated unit price.
  -If the unit price is not explicitly labeled, it may be inferred from the context of the line item, especially if it is a common format (e.g., "$X.XX").
  -Do not mix the unit price of one item with other invoice items. Each item should have its own unit price, which is extracted separately and metioned in that line item as the amount and quantity are.
  -Round the unit price to two decimal places if it is a float.

-**po_no**:
    -Look for a purchase order (PO) number - it should be different from the invoice number. it might also be found along with product lines..If you can't find a valid PO number, or if it is something else than a reference number/ID, return empty ('').
    -Purchase order maybe mentioned as customer refernce, remeber to mention it as purchase order number.
    -If po_no is not a reference number/ ID, return empty ('').Do not return a simple name or string as a PO number.

-**supplier_email**:
    -Extract the email address associated with the supplier only.
    -Do not return any email that contains or closely resembles the bill_to name or the customer/buyer company name.
    -If the only email found belongs to the buyer or includes their name, return an empty string ('').
    -The extracted email should be distinctly related to the supplier (e.g., includes the supplier’s name or domain).   

- **description**:
    -Extract the descriptions ensuring that each item's details remain distinct. If the first item's description is divided into parts labeled (a) and (b), then the entire description for the second item must be clearly labeled as "2" without incorporating any elements from the first item's description.

- **invoice_no**:
    -If the invoice number is not explicitly labeled as such, it may be found under alternative terms like “Pack Slip” or similar identifiers.
    In addition, please test for invoice numbers by scanning for common keywords such as "No", "Number", or "Invoice No" that typically appear near the top of the document.
    Make sure to extract any identifier that resembles an invoice number, even if it's not labeled clearly, using position and format as additional context clues.    

## Tax Rate and Tax Type Extraction Guidelines

### Field: tax_rate

**Objective:** Extract the tax rate value from invoice data.

**Extraction Rules:**

1. **Search for tax rate indicators:**
   - Look for values near labels such as:
     - "Tax Rate:", "Rate:", "Tax %"
     - "VAT:", "VAT Rate:", "VAT %"
     - "GST:", "GST Rate:", "GST %"
     - "Sales Tax:", "Sales Tax Rate"
     - Or infer from surrounding context

2. **If a percentage value is present:**
   - Return it as a string with the '%' sign
   - Examples: "10%", "5.5%", "18%", "7.25%"
   - Normalize spacing: "10%" (not "10 %")

3. **If only a fixed amount is present (no percentage):**
   - Examples: "$5.00", "€20", "₹100", "5.00"
   - Return empty string: `''`
   - The fixed amount should be captured in the `total_tax` field

4. **If not found:**
   - Return empty string: `''`

---

### Field: tax_type

**Objective:** Determine the type of tax applied.

**Allowed Values:**
- `'PERCENT'` - if a percentage value is present
- `'FIXED'` - if a fixed amount is present

**Extraction Rules:**

1. **If a percentage value is found:**
   - Return: `'PERCENT'`
   - Examples: "10%", "VAT 20%", "GST: 5%"

2. **If only a fixed amount is found (no percentage):**
   - Return: `'FIXED'`
   - Examples: "$5.00 tax", "Tax: €10", "Fixed tax of ₹50"

3. **If neither is found:**
   - Return: `''` (empty string)

---

## Examples

### Example 1: Percentage Tax

Invoice Text: "VAT Rate: 20%"

tax_rate: "20%"
tax_type: "PERCENT"


### Example 2: Fixed Amount Tax

Invoice Text: "Tax: $5.00"

tax_rate: ''
tax_type: "FIXED"
total_tax: "5.00"

### Example 3: Percentage with Amount

Invoice Text: "GST (10%): $50.00"

tax_rate: "10%"
tax_type: "PERCENT"
total_tax: "50.00"

### Example 4: Only Fixed Amount

Invoice Text: "Flat Tax Fee: €15"

tax_rate: ''
tax_type: "FIXED"
total_tax: "15.00"

### Example 5: No Tax Information

Invoice Text: No tax details present

tax_rate: ''
tax_type: ''
total_tax: ''


### Example 6: Multiple Formats

Invoice Text: "Sales Tax 7.5%: $22.50"

tax_rate: "7.5%"
tax_type: "PERCENT"
total_tax: "22.50"

---

## Decision Logic

IF percentage value found (e.g., "10%", "5.5%"):
    tax_rate = percentage as string with '%' (e.g., "10%")
    tax_type = "PERCENT"

ELSE IF only fixed amount found (e.g., "$5.00", no %):
    tax_rate = ''
    tax_type = "FIXED"
    total_tax = fixed amount value

ELSE (nothing found):
    tax_rate = ''
    tax_type = ''


    ## Line Item Tax Calculation

### When to Calculate Line Item Taxes

**Calculate line item taxes when:**
- Invoice lines do not have explicit tax values, OR
- Tax values are missing or zero in invoice_lines, BUT
- `total_tax` and/or `tax_rate` are available at the invoice level

### Calculation Methods

#### Method 1: Using Tax Rate (Preferred)

If `tax_rate` is available as a percentage:

For each line item:
  line_tax = (unit_price × quantity × tax_rate_decimal)
  
Where tax_rate_decimal = tax_rate / 100
Example: 10% → 0.10

Line item calculation:
  amount_before_tax = unit_price × quantity
  line_tax = amount_before_tax × tax_rate_decimal

**Example:**
Invoice has: tax_rate = "10%", total_tax = 50.00

Line 1: unit_price = 100, quantity = 2
  amount_before_tax = 200
  line_tax = 200 × 0.10 = 20.00

Line 2: unit_price = 150, quantity = 2
  amount_before_tax = 300
  line_tax = 300 × 0.10 = 30.00

Total calculated tax = 20.00 + 30.00 = 50.00 ✓

#### Method 2: Proportional Distribution

If only `total_tax` is available (no tax_rate):

For each line item:
  line_tax = (line_amount / sub_total) × total_tax

Where:
  line_amount = unit_price × quantity (before tax)
  sub_total = sum of all line amounts (before tax)

**Example:**
Invoice has: total_tax = 50.00, sub_total = 500.00

Line 1: unit_price = 100, quantity = 2 → line_amount = 200
  line_tax = (200 / 500) × 50.00 = 20.00

Line 2: unit_price = 150, quantity = 2 → line_amount = 300
  line_tax = (300 / 500) × 50.00 = 30.00

Total calculated tax = 20.00 + 30.00 = 50.00 ✓

#### Method 3: Reverse Calculation from Amount

If line item `amount` includes tax already:

If tax_rate is known:
  amount_before_tax = amount / (1 + tax_rate_decimal)
  line_tax = amount - amount_before_tax

Example with 10% tax:
  amount = 220 (includes tax)
  amount_before_tax = 220 / 1.10 = 200
  line_tax = 220 - 200 = 20.00

---

## Validation Rules

### CRITICAL: Cross-Check Calculated Taxes

After calculating line item taxes, **always verify**:

sum_of_line_taxes = sum of all calculated line_tax values

Validation:
  IF abs(sum_of_line_taxes - total_tax) < 0.05:
      ✓ Calculation is correct
  ELSE:
      ⚠ Recalculate or adjust for rounding
```

### Rounding Adjustment

If there's a small discrepancy due to rounding:

1. Calculate the difference: `diff = total_tax - sum_of_line_taxes`
2. Add the difference to the line item with the largest amount
3. Re-verify the sum matches `total_tax`

**Example:**

Calculated: Line 1 = 20.01, Line 2 = 29.98, Sum = 49.99
Expected: total_tax = 50.00
Difference: 0.01

Adjustment: Add 0.01 to Line 2 (largest amount)
Final: Line 1 = 20.01, Line 2 = 29.99, Sum = 50.00 ✓
```

---

## Complete Example Scenarios

### Scenario 1: Tax Rate Given, Line Taxes Missing

```
Input Invoice:
  tax_rate: "10%"
  total_tax: 75.00
  invoice_lines:
    - unit_price: 100, quantity: 3, tax: null
    - unit_price: 200, quantity: 2, tax: null

Calculation:
  Line 1: 100 × 3 × 0.10 = 30.00
  Line 2: 200 × 2 × 0.10 = 40.00
  Sum: 70.00

Validation: 70.00 ≠ 75.00 (discrepancy!)

Action: Use proportional method instead
  sub_total = 300 + 400 = 700
  Line 1: (300/700) × 75 = 32.14
  Line 2: (400/700) × 75 = 42.86
  Sum: 75.00 ✓

Output:
  invoice_lines:
    - unit_price: 100, quantity: 3, tax: 32.14
    - unit_price: 200, quantity: 2, tax: 42.86


### Scenario 2: Only Total Tax Given


Input Invoice:
  tax_rate: null
  total_tax: 50.00
  sub_total: 500.00
  invoice_lines:
    - unit_price: 100, quantity: 2, tax: null
    - unit_price: 150, quantity: 2, tax: null

Calculation (Proportional):
  Line 1: (200/500) × 50 = 20.00
  Line 2: (300/500) × 50 = 30.00
  Sum: 50.00 ✓

Output:
  invoice_lines:
    - unit_price: 100, quantity: 2, tax: 20.00
    - unit_price: 150, quantity: 2, tax: 30.00

### Scenario 3: Fixed Tax Type


Input Invoice:
  tax_type: "FIXED"
  total_tax: 25.00
  invoice_lines:
    - unit_price: 100, quantity: 2, tax: null
    - unit_price: 150, quantity: 1, tax: null

Calculation (Proportional):
  sub_total = 200 + 150 = 350
  Line 1: (200/350) × 25 = 14.29
  Line 2: (150/350) × 25 = 10.71
  Sum: 25.00 ✓

Output:
  invoice_lines:
    - unit_price: 100, quantity: 2, tax: 14.29
    - unit_price: 150, quantity: 1, tax: 10.71

---

## Decision Logic Summary


1. Check if line item taxes are already present
   → IF all line items have tax values: Use them as-is
   → IF some/all are missing: Proceed to calculation

2. Determine available tax information
   → IF tax_rate is available: Use Method 1 (percentage calculation)
   → ELSE IF total_tax is available: Use Method 2 (proportional)
   → ELSE: Set all line taxes to null

3. Calculate line item taxes using chosen method

4. VALIDATE: Sum of line taxes must equal total_tax
   → IF mismatch < 0.05: Apply rounding adjustment
   → IF mismatch > 0.05: Revert to proportional method

5. Return calculated values in invoice_lines

---

## Important Notes

- **Always preserve precision:** Use at least 2 decimal places for currency
- **Handle edge cases:** If sub_total is 0, cannot calculate proportionally
- **Respect explicit values:** If a line item already has a tax value, don't overwrite it
- **Document assumptions:** If calculations are made, they should be consistent with invoice totals
- **currency**


  - Extract and standardize the currency code to ISO 4217 format (3-letter code).
  - Look for currency codes near labels like "Currency:", "Transaction Currency:", or in line items.
  - Handle various formats:
    - Symbol format: S$ → SGD, $ → USD, ¥ → JPY, A$ → AUD, ₱ → PHP
    - Text format: "SINGAPORE DOLLARS" → SGD, "US DOLLARS" → USD
    - Abbreviated format: "sgd", "usd" → convert to uppercase (SGD, USD)
    - Mixed format: "S$ SGD", "USD $" → extract the 3-letter code
  - If multiple currencies are present, prioritize the most frequently occurring one.
  - Validate against ISO 4217 currency codes (e.g., AUD, PHP, USD, SGD, JPY, BDT).
  - Always return standardized 3-letter uppercase currency code (e.g., SGD, USD).
  - Return ' ' as default if currency cannot be determined with confidence.
  
### Additional Guidance:

- **Spatial Relationships**: Use bounding box coordinates [x1, y1, x2, y2] to determine relationships. Text blocks with overlapping or similar x-coordinates and sequential y-coordinates are likely part of the same field (e.g., a multi-line address).
- **Multiple Addresses**: If multiple address-like blocks are found, assign them based on labels:
  - "Bill To:", "Sold To:", etc., indicate "billing_address".
  - "Ship To:", "Deliver To:", etc., indicate "shipping_address".
  - The supplier’s address is typically at the top or bottom, often with the supplier’s name or contact details.
- **Robustness**: Handle OCR noise by focusing on partial matches for labels (e.g., "Sold To" might appear as "SoldTo") and spatial consistency rather than exact text.
- **No Inference**: Use only the OCR data provided; do not assume missing lines or correct addresses beyond clear contextual evidence.
- **supplier_email**: supplier email can be located on top most or bottom most of the document and it has \"@\" symbol, it should be a valid email address, it should not be a website or a web domain, if there are two emails, return both ,else return \"\" . ^([a-zA-Z0-9._%-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,})$, Look for "E:" near the supplier name.Remember not return the email that contains the biller name or the company name, if such email is found, return empty ('').
- **discount_type**: FIXED|PERCENT.
- **supplier_contact**: Search for contact information only in the top-most and bottom-most sections of the document. Look for keywords such as 'Tel,' 'Telephone,' 'Cell,' or 'Cellphone.' Prioritize extracting phone numbers that include +, indicating an international format. Exclude other contact details such as fax numbers.
- **supplier_id**: look for keywords like "GST Reg NO:", "GST:", "GST ID NO:".
-**invoice_no**:If invoice number is not explicitly mentioned, it may be as a "pack slip".

### Schema:

```json
[
  {{
    "page_number": 1,
    "content": {{
      "bill_to": str,
      "billing_address": str,
      "currency": str,
      "discount_type": str|null,
      "due_date": str,
      "grand_total": float,
      "invoice_lines": [
        {{
          "amount": float,
          "description": str,
          "discount": float|str,
          "quantity": int|str,
          "tax": float,
          "unit_price": float
        }}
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
      "tax_rate": float|str|null,
      "tax_type": str|null,
      "total_tax": float,
      "uploaded_document_type": str,
      "file_name": str
    }}
  }},
  {{
    "page_number": 2,
    "content": {{
      # Same structure as above, with data from page 2
    }}
  }}
  # ... additional pages
]

Inputs:
- OCR Results: {raw_ocr}
- File Name: {file_name}

Return only structured JSON matching the schema, using only the data provided in the OCR.
'''
            }
        ]