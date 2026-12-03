# Design system

The directory opens in a white and blush theme with deep pink actions (#BE185D), bright pink accents (#F472B6), and plum text. The optional dark theme uses the same brand identity. Brand action and accent colours are deployment variables. Use Plus Jakarta Sans for controls and body copy and Manrope for editorial headings. Start body and select text at 16px and pair headings with generous line height and spacing.

The homepage places the location search directly below the hero. Only the country picker appears initially. A country choice reveals its city or town picker. A city choice reveals a neighbourhood picker when neighbourhoods exist. Changing a parent resets its children. Dropdown search supports arrow keys, Enter, Escape, and touch. Name and sort controls open through the optional filters button. City imagery represents destinations and stays separate from verified profile cards.

Use visible focus states, condensed navigation on smaller screens, and reduced-motion support for icon and card effects. Published artwork must be approved. Destination illustrations are generated editorial assets. The directory only renders actual eligible profiles.

The account pages show a locally bundled Africa GeoJSON map. The map reads town and neighbourhood names from the directory catalog. Desktop hover previews a country or town, and buttons support the same drill-down for keyboard and touch. Towns and neighbourhoods with a mapped public point receive a pin. Other entries remain in the location list. Pins represent public place references, and the coastline is generalized at neighbourhood zoom.

Country boundaries and selected lakes use public-domain [Natural Earth v5.1.2 data](https://www.naturalearthdata.com/about/terms-of-use/). Public place points are a filtered and rounded extract of [GeoNames](https://www.geonames.org/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The Kiembeni pin uses the public facility as a neighbourhood reference point. [Kenya Master Health Facility Registry](https://kmhfr.health.go.ke/public/facilities/cebc4b49-bf7b-4144-94a7-67fe9febebc9)

Account access prioritizes the Google Identity Services button, with email fields available through a disclosure. Loading, unconfigured and consent-gated states use Google's multicolour mark on a disabled button. [Google branding guidelines](https://developers.google.com/identity/branding-guidelines)
