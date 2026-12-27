/** Illustrative stock photos chosen by dish name or cuisine. They are not the restaurants' own photos. */
const PHOTOS: [RegExp, string][] = [
  [/biryani/i, "1589302168068-964664d93dc0"],
  [/prawn/i, "1565680018434-b513d5e5fd47"],
  [/crab/i, "1559737558-2f5a35f4523b"],
  [/fish|seafood/i, "1519708227418-c8fd9a32b7a2"],
  [/noodle/i, "1569718212165-3a8278d5f624"],
  [/fried rice|manchurian|chinese|rice/i, "1512058564366-18510be2db19"],
  [/brownie|dessert/i, "1578985545062-69928b1d9587"],
  [/salad|sprouts|healthy|khichdi|bowl/i, "1512621776951-a57141f2eefd"],
  [/paneer/i, "1631452180519-c014fe946bc7"],
  [/dosa|idli|upma|south indian/i, "1589301760014-d929f3979dbc"],
  [/chicken|rogan|mutton/i, "1598515214211-89d3c73ae83b"],
  [/puri|dabeli|bhaji|vada|street/i, "1601050690597-df0568f70950"],
  [/thali|dal|north indian/i, "1546833999-b9f581a1996d"],
  [/paratha|bhature/i, "1565557623262-b51c2513a641"],
];

export function photoFor(...labels: string[]) {
  for (const label of labels) {
    const match = PHOTOS.find(([pattern]) => pattern.test(label));
    if (match) return `https://images.unsplash.com/photo-${match[1]}?auto=format&fit=crop&w=600&q=70`;
  }
  return null;
}
