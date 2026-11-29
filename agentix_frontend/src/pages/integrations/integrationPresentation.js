export function filterProviders(providers, { search = "", category = "all", tab = "all" } = {}) {
  const query = search.trim().toLowerCase()
  return providers.filter((provider) => {
    const status = provider.connection_status || {}
    const matchesSearch =
      !query ||
      provider.display_name?.toLowerCase().includes(query) ||
      provider.description?.toLowerCase().includes(query) ||
      provider.supported_capabilities?.some((capability) =>
        capability.toLowerCase().includes(query),
      )
    const matchesCategory = category === "all" || provider.category === category
    const matchesTab =
      tab === "all" ||
      (tab === "connected" && status.connected) ||
      (tab === "available" && provider.implemented && !status.connected)
    return matchesSearch && matchesCategory && matchesTab
  })
}

export function providerStats(providers) {
  return {
    connected: providers.filter((provider) => provider.connection_status?.connected).length,
    available: providers.filter(
      (provider) => provider.implemented && !provider.connection_status?.connected,
    ).length,
    comingSoon: providers.filter((provider) => !provider.implemented).length,
  }
}
