const paths = {
  phone: 'M6 3h2l2 5-2 2a14 14 0 0 0 6 6l2-2 5 2v2.5A2.5 2.5 0 0 1 18.5 21 17 17 0 0 1 3 5.5 2.5 2.5 0 0 1 6 3Z',
  person: 'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21v-2a8 5 0 0 1 16 0v2',
  mail: 'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM3 6l9 7 9-7',
  lock: 'M7 10V7a5 5 0 0 1 10 0v3M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2ZM12 14v3',
  eye: 'M2 12Q12-3 22 12 12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  hide: 'M2 2l20 20M9 5Q17 3 22 12l-3 4M6 6l-4 6q5 9 14 6',
  arrow: 'M4 12h16m-7-7 7 7-7 7',
  back: 'M20 12H4m7-7-7 7 7 7',
  plus: 'M12 4v16M4 12h16',
  send: 'M21 3L3 10l8 3 3 8 7-18ZM11 13 21 3',
  copy: 'M9 9h12v12H9zM5 15H3V3h12v2',
  logout: 'M10 4H4v16h6M9 12h12m-5-5 5 5-5 5',
}

export function Icon({ name }: { name: keyof typeof paths }) {
  return <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.75"><path d={paths[name]} /></svg>
}
