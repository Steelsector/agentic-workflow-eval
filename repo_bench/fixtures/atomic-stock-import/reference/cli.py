import csv,json,sqlite3,sys,storage
path,action,*args=sys.argv[1:]
storage.init(path)
if action!="import": raise SystemExit(2)
try:
    with open(args[0],newline="",encoding="utf-8") as f:
        reader=csv.reader(f)
        if next(reader,None)!=["sku","qty"]: raise ValueError("header")
        rows=[(sku,int(qty)) for sku,qty in reader]
    print(json.dumps({"inserted":storage.import_rows(path,rows)}))
except (ValueError,sqlite3.IntegrityError):
    print(json.dumps({"error":"invalid import"})); raise SystemExit(3)
