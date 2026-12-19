import re
def parse_stipend(text):
    if text.strip().lower() == 'unpaid':
        return 0
    cleaned_text=text.replace(",","")
    digits=re.findall(r"\d+", cleaned_text)
    if not digits:
        return None
    max_val=max([int(d) for d in digits])
    if "/month" not in cleaned_text:
        max_val=max_val//12
    return max_val

def passes_filters(job,filters):
    stipend_filter=filters.get('stipend')
    if stipend_filter is not None:
        val=parse_stipend(job['stipend'])
        if val==0:
            return False
        if val is not None and val<stipend_filter:
            return False

    location_filter=filters.get('location')
    if location_filter is not None:
        locstr=", ".join(job['location']).lower()
        city_match=location_filter.lower() in locstr
        remote='work from home' in locstr or 'remote' in locstr
        unknown=locstr in ('','india')
        if not (city_match or remote or unknown):
            return False
    return True
    


if __name__=="__main__":
    print(parse_stipend("₹10,000 - 15,000 /month"))  # 15000
    print(parse_stipend("₹3,00,000 /year")  )        # 25000.0
    print(parse_stipend("Unpaid")  )                 # 0
    print(parse_stipend("Performance based") )       # None

