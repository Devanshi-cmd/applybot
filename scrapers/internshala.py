from bs4 import BeautifulSoup
import requests

headers={
    "User-Agent":"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"
}
url="https://internshala.com/internships/"
response = requests.get(url,headers=headers,timeout=15)

print(response.status_code)

soup=BeautifulSoup(response.text, 'html.parser')

#gives the list of all the cards present on the page
cards=soup.find_all(class_="individual_internship")
print(len(cards))

#now we are scraping data out of each individual card - card 0
title_tag=cards[0].find("a",class_="job-title-href")
title=title_tag.get_text(strip=True)
link=title_tag.get("href")
job_id=cards[0].get(key="internshipid")

company=cards[0].find("p",class_="company-name").get_text(strip=True)

locations=cards[0].find("div",class_="locations").get_text(strip=True)
stipends=cards[0].find("span",class_="stipend").get_text(strip=True)

print(title)
print(link)
print(company)
print(job_id)
print(locations)
print(stipends)




