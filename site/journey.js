// The four beats share one origin and the selected atlas row. No network calls or timers.
const fmt = value => value == null ? '—' : Number(value).toLocaleString('en-US')
const exact = value => Number(value).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const time = value => value == null ? 'Unavailable' : exact(value) + ' min'

export function gridCautions(row) {
  if (row?.cohort !== 'zip_grid_1km' || !row.sample_cells) return []
  const n = row.accredited_routes
  return [
    n === 0 ? 'No sampled cells have both drives.' : n < 5 ? 'Fewer than five cells have both drives.' : '',
    n > 0 && n < row.sample_cells / 2 ? 'Paired coverage is below 50%.' : ''
  ].filter(Boolean)
}

// The drawing is a schematic. Only the adjacent counts and measures describe this geography.
function drawing(kind, step, hasAny, hasPair) {
  const grid = kind === 'grid'
  const housing = kind === 'housing'
  const dots = (grid ? [[32,35],[33,76],[82,26],[74,73],[129,38],[121,82],[168,28],[165,79]]
    : housing ? [[32,35],[96,27],[125,81],[180,63]]
    : [[32,35],[65,23],[37,87],[103,44],[91,78],[179,90],[126,15]])
    .map(([x,y],i) => `<circle class="hj-point" style="animation-delay:${i*36}ms" cx="${x}" cy="${y}" r="${housing?5:3.7}"/>`).join('')
  const lots = grid
    ? '<path d="M4 4H196V100H4ZM52 4V100M100 4V100M148 4V100M4 52H196"/>'
    : housing
      ? '<path d="M6 7H190V98H6ZM57 7V48L81 64V98M57 48H151V98M151 48L168 7M6 70H81"/>'
      : '<path d="M7 7H190V97H7ZM51 7V70H7M82 7V51M7 51H107V7M28 51V70M71 51V97M107 51L161 97M115 7L164 56H190M146 7V38M107 77V97M70 72H129L167 34V7M157 93L190 60"/>'
  const marker = (x,y,color) => `<g transform="translate(${x} ${y})"><circle r="10.5" fill="${color}" stroke="white" stroke-width="2"/><path d="M0 -4V4M-4 0H4" stroke="white" stroke-width="2.5"/></g>`
  const plus = (path,x,y,c,delay) => `<path class="hj-road" style="animation-delay:${delay}ms" pathLength="1" d="${path}" stroke="${c}"/>${marker(x,y,c)}`
  return `<svg viewBox="0 0 200 104" aria-hidden="true" focusable="false">
    <g fill="none" stroke="#b8d4d2" stroke-width="1.3" opacity="${step ? .6 : 1}">${lots}</g>
    ${!step ? `<g stroke="white" stroke-width="1" fill="#148478">${dots}</g>` :
      `<g fill="none" stroke="#cfdfdf" stroke-width="4"><path d="M0 35H53L76 58H131L144 45H200M0 84H29L53 60V35M95 0V36L115 56V106M152 0V28L171 47V102M64 102V68L100 32H155"/></g>
       ${hasAny ? plus('M32 35H53L76 58H95V32H143',143,32,'#007568',0) : ''}
       ${hasPair ? plus('M32 35V63L54 85H129L151 63H171V83',171,83,'#285987',110) : ''}`}
    <circle fill="#fff" cx="32" cy="35" r="8" stroke="#163c4d" stroke-width="2"/>
    <circle cx="32" cy="35" r="3.8" fill="#163c4d"/>
  </svg>`
}

function introduction(r, kind, n) {
  if (!n) return kind === 'housing'
    ? 'This area has no assigned housing units in the Census layer. Try a nearby ZIP area or check for parcel coverage.'
    : 'This area has no qualifying records in the current layer. Check the Census housing layer for a separate estimate.'
  if (kind === 'grid') return `${r.parcel_records?'This grid predates parcel coverage in this area.':'No parcels qualified in this state’s part of the ZIP area.'} From ${fmt(r.source_blocks)} Census blocks with housing, we chose the block point nearest the center of each occupied 1 km² cell. Each cell counts once.`
  if (kind === 'housing') return `We start at one point in each of ${fmt(r.blocks_with_housing)} Census blocks with housing. Its drive counts once for every housing unit in that block, including vacant units.`
  const matches = r.building_screen ? ` ${fmt(r.building_screen)} qualified through a mapped residential building.` : ''
  return `We check local property records for residential use, remove duplicates and check each parcel against geographic boundaries. Each qualifying parcel counts once.${matches}`
}

function mapReading(r, n, metric, destination) {
  const prefix = destination === 'clinic' ? 'clinic' : 'accredited'
  const dest = prefix === 'clinic' ? 'Any ACHA site' : 'Accredited center'
  const reached = r[prefix + '_routes'] ?? 0
  const rows = {
    minutes: ['Median drive time', ' min', 120, r['median_'+prefix+'_minutes'],
      `Of ${fmt(n)} counted here, ${fmt(reached)} have a modeled drive to this destination group. Half of those drives take this long or less and half take this long or more.`],
    miles: ['Median distance', ' mi', 100, r['median_'+prefix+'_miles'],
      `The distance follows the fastest route for each starting point. The median uses the ${fmt(reached)} successful drives, weighted according to the selected layer.`],
    pct: ['Over one hour', '%', 100, r[prefix+'_pct_over_60'],
      `This is the share of the ${fmt(reached)} successful drives longer than 60 minutes. Missing routes stay out of the percentage.`],
    missing: ['Missing routes', '%', 100, r[prefix+'_missing_pct'],
      `The model could not find this drive for ${fmt(n-reached)} of ${fmt(n)}. Compare coverage between areas before comparing travel times.`],
    extra: ['Median extra time', ' min', 60, r.median_extra_minutes,
      `This is the median additional time to reach an accredited center across ${fmt(r.accredited_routes ?? 0)} paired results. A value of zero is possible when the closest listed site is accredited.`]
  }
  const [title,unit,cap,value,body] = Object.hasOwn(rows,metric) ? rows[metric] : rows.minutes
  const valid = n > 0 && Number.isFinite(value)
  const legend = valid ? `<div class="hj-scale" aria-hidden="true"><div><i style="left:${Math.min(100,Math.max(0,value*100/cap))}%"></i></div><span>0</span><span>${cap}${unit}${unit==='%'?'':'+'}</span></div>` : ''
  return {
    title, legend, value: valid ? exact(value)+unit : 'Unavailable',
    destination: metric === 'extra' ? 'Both destination groups' : dest,
    body: valid ? body : n ? 'The model could not calculate this measure here. Check missing routes or try the other destination group.' : 'This area has no observations in the selected layer. A blank value means the result is unavailable.'
  }
}

function basisKind(r,basis) {
  if (r?.cohort==='zip_grid_1km' || basis==='grid') return 'grid'
  if (r?.cohort==='housing_2020' || basis==='housing') return 'housing'
  return 'parcel'
}

export function journeyFrame({row, basis, metric='minutes', destination='accredited', meta={}}={}, index=0) {
  const r = row || {}
  const kind = basisKind(r,basis)
  const n = (kind === 'grid' ? r.sample_cells : r.records) ?? 0
  const paired = r.accredited_routes ?? 0
  const routed = r.clinic_routes ?? 0
  const unit = {grid:'sampled cells',housing:'housing units',parcel:'residential parcels'}[kind]
  const a = r.median_clinic_minutes, b = r.median_accredited_minutes, extra = r.median_extra_minutes
  const reading = mapReading(r,n,metric,destination)
  let title, figure, text, more = ''
  const big = (amount,caption) => `<div><strong class="hj-number">${amount}</strong><span>${caption}</span></div>`
  if (index === 0) {
    title = n ? {grid:'Choose a point in each cell', housing:'Count each housing unit', parcel:'Find residential parcels'}[kind] : 'Check what’s covered'
    figure = (n ? drawing(kind,0) : '') + big(fmt(n),unit)
    text = introduction(r,kind,n)
    if (kind==='grid' && n) more = '<p>We select points before checking routes. The estimate stays out of state and national results.</p>'
  } else if (index === 1) {
    title = 'Find the fastest drive to each group'
    figure = (n ? drawing(kind,1,routed,paired) : '') + `<div class="hj-pair"><span>Any ACHA site</span><strong>${time(a)}</strong><span>Accredited center</span><strong>${time(b)}</strong></div>`
    text = `We look for a road within 300 meters of the starting point, then compare the fastest drives to any of ${fmt(meta.sites??392)} listed sites and to the ${fmt(meta.accredited??62)} individually accredited sites. Either drive can cross a state line.`
    more = n ? `<p>Each median uses successful drives. Of ${fmt(n)} ${unit}, ${fmt(routed)} have an any-site drive and ${fmt(paired)} have both.${r.no_road_300m ? ' '+fmt(r.no_road_300m)+' are beyond the road matching limit.' : ''}</p>` : '<p>There are no starting points for this layer here.</p>'
  } else if (index === 2) {
    title = 'Compare each pair before taking the median'
    const ratio = n ? paired/n*100 : 0
    figure = `<div class="hj-coverage"><span>${fmt(paired)} of ${fmt(n)}</span><div><i style="width:${ratio}%"></i></div><span>with both drives</span></div>` + big(time(extra),'Median extra time')
    text = paired ? 'For every starting point with both drives, subtract the any-site time from the accredited-center time. Order those differences and take the middle value, averaging the middle two when needed.' : 'No starting point here has both drives. We leave extra time blank because a single drive cannot establish a difference.'
    if (Number.isFinite(extra) && Number.isFinite(a) && Number.isFinite(b)) {
      const rounded = value => Number(exact(value).replaceAll(',',''))
      const diff = rounded(b) - rounded(a)
      const same = exact(diff)===exact(extra)
      more = `<details><summary>${same ? 'Why pair the drives?' : 'Why '+time(extra)+' instead of '+time(diff)+'?'}</summary><p>Subtracting the two displayed medians gives ${exact(b)} − ${exact(a)} = ${time(diff)}. Those middle drives may start in different places. Pairing compares the two destinations from the same starting point.${same ? ' The rounded answers happen to agree here.' : ''}</p></details>`
    }
  } else {
    title = reading.title
    figure = big(reading.value,reading.destination) + reading.legend
    text = reading.body
    more = `<p>${kind==='grid' ? 'Dots identify ZIP estimates. Compare them with other grid estimates and check the sample size.' : 'Compare areas using the same layer and measure. Select a row to see the local result.'} The model estimates travel time. It does not measure appointment availability.</p>`
  }
  const flags = gridCautions(r)
  return `<h3>${title}</h3><div class="hj-figure">${figure}</div><p>${text}</p>${more}${flags.length? `<p class="hj-caution">${flags.join(' ')}</p>`:''}`
}
 
export function mountJourney(element, options={}) {
  const {row,basis,label,step=0,onExplore,onStep} = options
  const kind = basisKind(row,basis)
  const labels = ['Origins', 'Drives', 'Extra time', 'Use it']
  const wrapper = document.createElement('section')
  wrapper.className = 'hj'
  wrapper.setAttribute('aria-label','How this result was calculated')
  wrapper.innerHTML = `<div class="hj-context"></div><div class="hj-steps" role="group" aria-label="Choose a step">
    ${labels.map((name,i)=>`<button type="button" aria-label="Step ${i+1} of 4, ${name}">${name}</button>`).join('')}
    </div><div class="hj-body" aria-live="polite" aria-atomic="true"></div>
    <div class="hj-actions"><button type="button" class="hj-back">Back</button>
    <button type="button" class="hj-next"></button></div>`
  const find = name => wrapper.querySelector('.hj-'+name)
  const steps = Array.from(find('steps').children)
  const body = find('body'), back = find('back'), next = find('next')
  find('context').textContent = [label, {grid:'ZIP estimate',housing:'2020 Census housing',parcel:'Residential parcels'}[kind]].filter(Boolean).join(' · ')
  element.replaceChildren(wrapper)
  let index = 0
  function show(i, userAction = false) {
    index = Math.min(3, Math.max(0, Number.isInteger(i) ? i : 0))
    steps.forEach((el,j) => {
      if (j===index) el.setAttribute('aria-current','step')
      else el.removeAttribute('aria-current')
    })
    const backFocused = document.activeElement===back
    back.hidden = index === 0
    next.textContent = index < 3 ? 'Next' : onExplore ? 'Back to map' : 'Start over'
    body.innerHTML = journeyFrame(options,index)
    if (userAction) {
      if (back.hidden && backFocused) steps[index].focus({preventScroll:true})
      const dialog = wrapper.closest('dialog')
      if (dialog && dialog.scrollTop) dialog.scrollTop = 0
      onStep?.(index)
    }
  }
  steps.forEach((button,i)=>button.onclick=()=>show(i,true))
  find('steps').onkeydown = event => {
    const pos = {ArrowLeft:(index+3)%4,ArrowRight:(index+1)%4,Home:0,End:3}[event.key]
    if (pos===undefined) return
    event.preventDefault()
    show(pos,true)
    steps[pos].focus({preventScroll:true})
  }
  next.onclick = () => index<3 ? show(index+1,true) : onExplore ? onExplore() : show(0,true)
  back.onclick = () => show(index-1,true)
  show(step)
  return {show, get step(){return index}}
}
