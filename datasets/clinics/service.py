"""Project eligible clinic locations and validate individually accredited flags."""
from services.validation.files import check


def eligible(rows, meta):
    output = []
    for row in rows:
        check(row['analysis_eligible'] in ('True','False'), 'Bad eligibility')
        if row['analysis_eligible'] == 'False':
            continue
        check(row['accredited_site'] in ('True','False'), 'Bad accreditation')
        check(float(row['clinic_road_gap_m']) <= 500, row['clinic_id'])
        check(row['profile_url'].startswith('https://www.achaheart.org/'), row['clinic_id'])
        visible = {k:row[k] for k in ('clinic','city','state','site_type','address','profile_url')}
        visible.update(clinic_id=int(row['clinic_id']), accredited_site=row['accredited_site']=='True',
                       lat=row['lat'], lon=row['lon'])
        output.append(visible)
    check(len(output)==len({r['clinic_id'] for r in output})==meta['sites'], 'Clinic snapshot mismatch')
    check(sum(r['accredited_site'] for r in output)==meta['accredited'], 'Accreditation mismatch')
    return output
