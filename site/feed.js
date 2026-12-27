// The ordinary feed link and the article list work without JavaScript.
const copy = document.getElementById('copy-feed')
const link = document.getElementById('rss')
const fallback = document.getElementById('feed-url')
const status = document.getElementById('feed-status')
copy.hidden = false
copy.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(link.href)
    fallback.hidden = true
    status.textContent = 'RSS link copied'
  } catch {
    fallback.value = link.href
    fallback.hidden = false
    fallback.focus()
    fallback.select()
    status.textContent = 'Copy the selected feed URL.'
  }
})
