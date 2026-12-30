/* What 100 right answers cost, in US$. The service calculates the API price of each answer (reader.usage). This file has its words, and
   result.js draws them in the table. All the text goes in as text, never as HTML. */
'use strict';
const cost = (() => {
  const dollars = usd => `$${usd === 0 ? '0' : usd < 0.1 ? usd.toLocaleString('en-US', {minimumSignificantDigits: 2, maximumSignificantDigits: 2}) : usd.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;

  /* The marks of an API price: "≈" when the provider does not sell these weights, and "at most" when the record does not say which tokens
     came from the cache. The difference of two such prices can be wrong in both directions, so the page does not name the cheaper one. */
  const marked = (usd, price) => `${price.at_most ? 'at most ' : ''}${price.mark ? '≈ ' : ''}${dollars(usd)}`;
  const source = ({provider, as_of, name, mark}) => [mark === 'similar' ? `${name}, a similar model` : mark ? 'Price of the base model' : '', provider, as_of].filter(Boolean).join(', ');
  const reference = (...prices) => prices.some(p => p.mark === 'similar' || p.at_most);
  const REFERENCE = 'Reference price only';
  return {dollars, marked, source, reference, REFERENCE};
})();
