import os
import json
from pathlib import Path
import pandas as pd
from pydantic import BaseModel, Field

# Install: pip install mistralai
from mistralai import Mistral, ImageURLChunk
from mistralai.extra import response_format_from_pydantic_model


# Define the bill structure
class BillData(BaseModel):
    party_name: str = Field(..., description="Company name from the main heading at top (e.g., 'JAY GANESH', 'EKTA ENTERPRISES', 'RK ENTERPRISES')")
    bill_no: str = Field(..., description="Bill number (3-4 digits ONLY from Bill No - box). This is a NUMBER, not a fraction. Read carefully: handwritten '5' looks like 'S', handwritten '8' looks like '8'. Examples: '941', '610', '718', '642'. NO slashes allowed in bill number.")
    date: str = Field(..., description="Date in format D-M-YYYY or DD-MM-YYYY or dd/mm/yyyy from Date - box on right side. Read the year carefully - it's usually 2024 or 2025. Example: '2/9/024' means '2/9/2024', '8-10-2025'")
    part_no: str = Field(..., description="Complete part number from Part No box - can be ALPHANUMERIC (contains both numbers AND letters). Read each character carefully. May include letters in part no.. Keep the extracted as xxxx xxxx xxxx this format space in between. Just check the difference between 5 and S")
    part_size: str = Field(..., description="Dimensions from Part Size box. THREE numbers separated by lowercase 'x'. Read each digit group completely - '144' is three digits (one-four-four), NOT two digits '72'. '60' is six-zero. Be careful with handwritten '4' which may look curved. Format examples: '1.6x188x2060', '4x416x740', '6x86x144', '1.6x188x2060'. Use lowercase 'x' between numbers.")
    strip_qty: str = Field(..., description="Value from Strip Qty box .If empty, use '0'. And the qty can also be in range like 1-20 so extract as it is.And also 1/12 or 1/2 such is given.")
    final_rate: str = Field(..., description="Final Rate value from the Final Rate row in table (decimal number). Example: '3.30', '0.66', '0.44', '0.33'. Always includes decimal point.")
    qty: str = Field(..., description="Qty value from the Qty row in table - numeric only. Read all digits carefully: '4408' is four-four-zero-eight (4 digits), '1688' is four digits, '890' is three digits. Don't miss any digits. Examples: '4408', '1688', '890'")
    amount: str = Field(..., description="Amount value from the Amount row in table - numeric with decimal point. MUST include decimal portion if present. '1939.52' includes cents (.52), NOT just '1939'. Read carefully: '582.60', '54648', '1939.52'. Include ALL digits including after decimal point.")
    

def process_bill_image(image_path, api_key):
    """Process a single bill image using OCR"""
    
    # Initialize Mistral client
    client = Mistral(api_key=api_key)
    
    print(f"Processing: {Path(image_path).name}")
    
    # Read image and convert to base64
    import base64
    with open(image_path, 'rb') as f:
        img_base64 = base64.b64encode(f.read()).decode('utf-8')
    
    # Create image URL chunk with base64 data
    image_url = f"data:image/jpeg;base64,{img_base64}"
    
    # Process with OCR
    response = client.ocr.process(
        model="mistral-ocr-latest",
        document=ImageURLChunk(image_url=image_url),
        document_annotation_format=response_format_from_pydantic_model(BillData),
        include_image_base64=False
    )
    
    # Extract the annotation data
    if hasattr(response, 'document_annotation'):
        result = response.document_annotation
        
        # Parse JSON string to dict
        if isinstance(result, str):
            result_dict = json.loads(result)
        elif isinstance(result, dict):
            result_dict = result
        elif hasattr(result, 'model_dump'):
            result_dict = result.model_dump()
        else:
            result_dict = result.__dict__
    else:
        raise Exception("No document_annotation found in response")
    
    # Replace None/empty with "-"
    for key in list(result_dict.keys()):
        if result_dict[key] is None or result_dict[key] == "" or result_dict[key] == "null":
            result_dict[key] = "-"
    
    result_dict['image_file'] = Path(image_path).name
    return result_dict



def save_to_excel(results, output_file):
    """Save results to Excel with formatting"""
    
    # Create DataFrame
    df = pd.DataFrame(results)
    
    # Reorder columns for better readability
    column_order = [
        'image_file',
        'party_name',
        'bill_no',
        'date',
        'part_no',
        'part_size',
        'strip_qty',
        'final_rate',
        'qty',
        'amount'
    ]
    
    # Only include columns that exist
    df = df[[col for col in column_order if col in df.columns]]
    
    # Save to Excel
    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Bills')
        
        # Get the worksheet
        worksheet = writer.sheets['Bills']
        
        # Auto-adjust column widths
        for idx, col in enumerate(df.columns, 1):
            max_length = max(
                df[col].astype(str).apply(len).max(),
                len(col)
            ) + 2
            worksheet.column_dimensions[chr(64 + idx)].width = min(max_length, 50)
    
    print(f"✅ Excel file saved: {output_file}")



def main():
    # ============ CONFIG ============
    BILLS_FOLDER = "bills"
    OUTPUT_JSON = "extracted_bills.json"
    OUTPUT_EXCEL = "Extracted_Bills.xlsx"
    MISTRAL_API_KEY = "GJGAkp04fpUfUGDbTI7f3MyzyUs7sMhY"  # ADD YOUR API KEY HERE
    # ================================
    
    if not MISTRAL_API_KEY:
        print("❌ Add your Mistral API key to MISTRAL_API_KEY variable")
        print("Get it from: https://console.mistral.ai/")
        return
    
    if not os.path.exists(BILLS_FOLDER):
        print(f"❌ Folder '{BILLS_FOLDER}' not found")
        return
    
    # Get all image files
    image_files = list(Path(BILLS_FOLDER).glob("*.jpg")) + \
                  list(Path(BILLS_FOLDER).glob("*.jpeg")) + \
                  list(Path(BILLS_FOLDER).glob("*.png"))
    
    if not image_files:
        print(f"❌ No images found in '{BILLS_FOLDER}'")
        return
    
    print(f"\nFound {len(image_files)} images\n")
    
    # Process each bill
    results = []
    for img_path in image_files:
        try:
            result = process_bill_image(str(img_path), MISTRAL_API_KEY)
            results.append(result)
            
            # Display extracted values
            print(f"  party_name: {result['party_name']}")
            print(f"  bill_no: {result['bill_no']}")
            print(f"  date: {result['date']}")
            print(f"  part_no: {result['part_no']}")
            print(f"  part_size: {result['part_size']}")
            print(f"  strip_qty: {result['strip_qty']}")
            print(f"  final_rate: {result['final_rate']}")
            print(f"  qty: {result['qty']}")
            print(f"  amount: {result['amount']}")
            print(f"✅ Success\n")
        except Exception as e:
            print(f"❌ Error: {e}\n")
            results.append({"error": str(e), "image_file": img_path.name})
    
    # Save to JSON
    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\n✅ Results saved to: {OUTPUT_JSON}")

    save_to_excel(results, OUTPUT_EXCEL)
    print(f"📊 Processed: {len(results)} bills")

    
if __name__ == "__main__":
    main()