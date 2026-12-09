/* $Id$ */
/*
 * Preinitialized DefaultFormatSettings / FormatSettings record for SysUtils.
 * Kept in its own object file so libpascal.a only links it on demand.
 */

struct p_fmtset {
	char longdaynames[7][16];
	char shortdaynames[7][8];
	char longmonthnames[12][16];
	char shortmonthnames[12][8];
	char shortdateformat[16];
	char longdateformat[32];
	char shorttimeformat[16];
	char longtimeformat[16];
	char decimalseparator;
	char thousandseparator;
	char dateseparator;
	char timeseparator;
};

struct p_fmtset _pfmtset = {
	{
		"\006Sunday",
		"\006Monday",
		"\007Tuesday",
		"\011Wednesday",
		"\010Thursday",
		"\006Friday",
		"\010Saturday"
	},
	{
		"\003Sun",
		"\003Mon",
		"\003Tue",
		"\003Wed",
		"\003Thu",
		"\003Fri",
		"\003Sat"
	},
	{
		"\007January",
		"\010February",
		"\005March",
		"\005April",
		"\003May",
		"\004June",
		"\004July",
		"\006August",
		"\011September",
		"\007October",
		"\010November",
		"\010December"
	},
	{
		"\003Jan",
		"\003Feb",
		"\003Mar",
		"\003Apr",
		"\003May",
		"\003Jun",
		"\003Jul",
		"\003Aug",
		"\003Sep",
		"\003Oct",
		"\003Nov",
		"\003Dec"
	},
	"\012yyyy-mm-dd",
	"\022dddd, mmmm d, yyyy",
	"\005hh:nn",
	"\010hh:nn:ss",
	'.',
	',',
	'-',
	':'
};
