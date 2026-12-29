// Parses each file named on the command line as JSON5, which covers JSON with comments and trailing commas.
// Exit status: 0 all are valid, 1 one is not.
for (const file of process.argv.slice(2)) {
  try {
    Bun.JSON5.parse(await Bun.file(file).text());
  } catch (error) {
    console.error(`${file}: ${error.message}`);
    process.exitCode = 1;
  }
}
