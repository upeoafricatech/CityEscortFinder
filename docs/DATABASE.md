# Database

Django migrations describe the implemented schema. Use UUIDs in public routes and PostgreSQL in Compose. SQLite provides a lightweight local test path.

```mermaid
erDiagram
    USER ||--o| PROFILE : owns
    USER ||--o{ SUBSCRIPTION : holds
    MEMBERSHIP_PLAN o|--o{ SUBSCRIPTION : classifies
    MEMBERSHIP_PLAN ||--o{ MEMBERSHIP_RATE : prices
    COUNTRY ||--o{ MEMBERSHIP_RATE : scopes
    COUNTRY ||--o{ REGION : has
    REGION ||--o{ CITY : has
    CITY ||--o{ AREA : contains
    CITY ||--o{ PROFILE : locates
    PROFILE ||--o{ CONTENT_REPORT : receives
    PROFILE ||--o{ PROFILE_VIDEO : owns
    CITY ||--o{ MASSAGE_AGENCY : locates
```

Email is the login identity. Country controls discovery availability immediately. A city derives its country through its region. Profiles retain private draft text, publication consent, moderation state, pause state, and independent age and identity verification timestamps. Active subscriptions are checked against UTC start and end timestamps on every public read. Membership plans and rates drive the listing catalog. The development video workflow stores reviewed and pending clips in private database records. Durable verification evidence, payment events, operation audit trails and CMS tables are planned.

`seed_locations` adds Kenya, Uganda, Tanzania, and South Africa, with public listing activation switched off for newly created countries. It populates major cities and towns, with selected neighbourhoods where available. The `listed_in_directory` flags on countries and cities control filter visibility independently of publication eligibility. Existing geographic records and draft references are preserved during upgrades. Additional countries and cities can be shown by setting their catalog flags in the Django admin.

The initial geography uses the [KNBS urban centres census](https://www.knbs.or.ke/wp-content/uploads/2023/09/2019-Kenya-population-and-Housing-Census-Volume-2-Distribution-of-Population-by-Administrative-Units.pdf), [Uganda population census](https://www.ubos.org/wp-content/uploads/2024/07/Censu-2024-PRELIMINARY-report.pdf), [Tanzania city census tables](https://data.un.org/Data.aspx?d=POP&f=tableCode%3A240%3BcountryCode%3A834), and [Statistics South Africa municipalities](https://www.statssa.gov.za/?page_id=4542). Neighbourhood references include the [Mombasa county statistical abstract](https://www.knbs.or.ke/reports/2025-county-statistical-abstracts-mombasa-county/), [Nairobi county ward data](https://husikanai.nairobi.go.ke/budgets/2), [Kampala Capital City Authority](https://camcamv.kcca.go.ug/home/knowyourwardone), and [Dar es Salaam Water and Sanitation Authority](https://dawasa.go.tz/press-releases/taarifa-kwa-wakazi-wa-mwenge-hadi-katikati-ya-mji-matengenezo-ya-dharura-yatakayoathiri-upatikanaji-huduma-ya-maji).

A draft may specify a neighbourhood belonging to its selected town. Changing town clears the previous neighbourhood unless the owner selects a valid replacement. Neighbourhood edits invalidate prior moderation approval.

An area can have one parent neighbourhood in its own town. Profiles store their most specific selected area. The local owner console validates the hierarchy and can search records by town or neighbourhood. Run `seed_locations --adopt-existing-areas` when upgrading a legacy flat catalog to keep its existing IDs. Geographical references include the [Mombasa county development plan](https://www.mombasa.go.ke/wp-content/uploads/2018/11/MSA-FINAL-CIDP-2018-22.pdf), [Kiambu urban development plan](https://kiambu.go.ke/wp-content/uploads/2024/11/Kiambu_ISUDP-Report-SEPT_2025_compressed.pdf), [Ruiru urban development plan](https://kiambu.go.ke/wp-content/uploads/2024/11/Ruiru_ISUDP-Report-MAY-2025.pdf), and [Kampala Statistical Abstract](https://kcca.go.ug/media/docs/Statistical-Abstract-2019.pdf).

The profile stores an optional private verified birth date and a separate age-display choice. Membership plans and country-specific rates are managed separately from subscription status. Seeded rates start as drafts awaiting review. Membership publication still uses the shared eligibility query and active subscription validity dates.
