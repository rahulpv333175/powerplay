// Keep metadata strings shared in memory while preserving the existing card interface.
export function expandRuntimeData(data) {
  if (data.ratingMetadata) for (const cards of [data.cards, data.auctionCards ?? {}]) {
    for (const card of Object.values(cards)) Object.assign(card, data.ratingMetadata);
  }
  return data;
}
