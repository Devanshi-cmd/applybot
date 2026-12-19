from bs4 import BeautifulSoup
import requests
from urllib.parse import quote
BASE = "https://internshala.com"

headers={
    "User-Agent":"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"
}

def handle_none(tag):
    if tag is None:
        return ""
    else:
        return tag.get_text(strip=True)

def fetch_page(url):
    response=requests.get(url,headers=headers,timeout=15)
    code=response.status_code
    if code!=200:
        raise Exception (f"Error{code} while fetching {url}")

    if response.url.rstrip('/')!=url.rstrip('/'):
        raise Exception(f"The asked url {url} doesnt matches with the given url {response.url}")

    return response.content

def parse_cards(html):
    jobs=[]    
    soup=BeautifulSoup(html, 'html.parser')
    cards=soup.find_all(class_="individual_internship")
    for card in cards:
        title_tag=card.find("a",class_="job-title-href")
        if title_tag is None:
            continue

        title=handle_none(title_tag)

        link=BASE + title_tag.get("href")

        job_id=card.get(key="internshipid")
        if job_id is None:
            continue

        p_tag=card.find("p",class_="company-name")
        company=handle_none(p_tag)

        container=card.find(class_="locations")
        if container is not None:
            locs=container.find_all("a") 
            locations=[handle_none(location) for location in locs]
        else:
            locations=[]

        stipend_tag=card.find("span",class_="stipend")
        if stipend_tag is None:
            stipend_tag=card.find("span",class_="desktop")

        stipends=handle_none(stipend_tag)

        employment_type=card.get(key="employment_type")
        skills_list=card.find_all("div",class_="job_skill")
        skills=[skill.get_text(strip=True) for skill in skills_list]

        job_desc={'id':job_id,'title':title,'company':company,'location':locations,'stipend':stipends,'link':link,'type':employment_type,'skills':skills,'source':'internshala'}
        jobs.append(job_desc)
    
    return jobs
    

#now we are scraping data out of each card based on the query given
def scrape_internshala(query,job_type):
    text_list=query.lower().split()
    slug="-".join(text_list)

    if job_type=='internship':
        category_url=BASE + f'/internships/{slug}-internship'
        keyword_url=BASE + f'/internships/keywords-{quote(query)}'
    else:
        category_url=BASE +f'/fresher-jobs/{slug}-jobs/'
        keyword_url=BASE + f'/jobs/keywords-{quote(query)}'
    try:
        html=fetch_page(category_url)
    except Exception as e:
        print(f"No category page for {query},using keyword search")
        html=fetch_page(keyword_url)

    return parse_cards(html)

if __name__=="__main__":
    internships=scrape_internshala("natural language processing", "internship")
    jobs=scrape_internshala("machine learning", "job")
    print("Internships found:",len(internships))
    print("Jobs found:",len(jobs))
    for i in internships[0:3]:
        print(i)
    for i in jobs[0:3]:
        print(i)
    







