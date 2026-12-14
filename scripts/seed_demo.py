from pathlib import Path
from scripts.verify_live import request
token=Path(".demo-token").read_text().strip()
result=request("https://mit0deyrtc.execute-api.ap-south-1.amazonaws.com/demo",token,"/feedback","POST",
               {"comment":"Synthetic sample for the KIET UC06 demonstration.","rating":5})
assert result["status"]==201,result
print(result)
