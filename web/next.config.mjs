/** @type {import('next').NextConfig} */
export default {
  reactStrictMode: false, // the board is a live stream; double-mounting the socket in dev is noise
};
