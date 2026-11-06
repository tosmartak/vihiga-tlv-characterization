# Reader-facing metadata for the integrated TLV build.
# Data values and validation definitions are owned by clean_tlv.R.

sentence <- function(x) if (nzchar(x)) paste0(sub("[.]+$", "", x), ".") else ""
join_text <- function(...) paste(Filter(nzchar, c(...)), collapse = " ")
season_phrase <- function(seasons) {
  if (identical(seasons, names(INPUTS))) return("All three seasons")
  paste(if (length(seasons) == 1L) "Season" else "Seasons", paste(sub("S", "", seasons), collapse = " and "))
}
stage_title <- c(germination = "germination", vegetative = "vegetative assessment",
  inflorescence = "inflorescence assessment", fruit = "fruit assessment",
  seed = "seed assessment", post_harvest = "post-harvest assessment")
stage_codes <- c(germination = "Germination", vegetative = "Vegetative",
  inflorescence = "Inflorescence", fruit = "Fruit", seed = "Seed", post_harvest = "Post Harvest")
sample_counts <- c(no_leaf_sample = "leaf samples", inflorescence_stalk_sample = "inflorescence stalk samples",
  no_fruit_slq_sample = "fruit or silique samples", no_pod_sample = "pod samples",
  no_peduncle_sample = "peduncle samples", no_plant_pod_frt_sample = "plants for fruit-stage measurements",
  no_plant_sample = "plants for seed-stage measurements", no_pod_frt_slq_seed_sample = "organs for seed assessment",
  no_seeds_to_sample = "seeds per sampled fruit")

readable_list <- function(values) {
  if (length(values) < 2L) return(paste(values, collapse = ""))
  paste(paste(head(values, -1L), collapse = ", "), "and", tail(values, 1L))
}

form_roles <- function(e, field, collected_only = TRUE) {
  Filter(function(q) !is.null(q) && (!collected_only || q$type != "calculate"),
    lapply(e$roles, function(form) form[[field]]))
}

form_crops <- function(e, season, q) {
  crops <- sort(unique(e$entries$species_group))
  # Project the deployed rules onto crop and stage. Keep response and repeat
  # conditions separate so a true crop gate never implies an answered question.
  allows <- function(q, crop, seen = character()) {
    if (q$name %in% seen) return(TRUE)
    gates <- c(vapply(q$ancestors, function(a) a$relevant, ""), q$relevant)
    for (gate in gates[nzchar(gates)]) {
      variables <- refs(gate)
      context <- setdiff(variables, c("stage", "crop_species"))
      if (!length(context)) {
        valid <- predicate(gate, function(name) if (name == "stage") stage_codes[[q$stage]] else crop)
        if (!isTRUE(valid)) return(FALSE)
      } else {
        tlv_assert(length(context) == 1L && identical(context, variables), paste("Mixed relevance rule needs editorial review", q$name))
        controller <- e$roles[[season]][[context]]
        tlv_assert(!is.null(controller), paste("Missing relevance controller", context))
        if (!allows(controller, crop, c(seen, q$name))) return(FALSE)
      }
    }
    TRUE
  }
  crops[vapply(crops, function(crop) allows(q, crop), logical(1))]
}

group_seasons <- function(text_by_season) {
  paste(vapply(unique(unname(text_by_season)), function(value) {
    seasons <- names(text_by_season)[text_by_season == value]
    if (!nzchar(value)) return("")
    if (identical(seasons, names(INPUTS))) return(value)
    paste0(season_phrase(seasons), ". ", value)
  }, ""), collapse = " ") |> trimws()
}

source_constraint <- function(q) {
  rule <- gsub("[[:space:]]", "", q$constraint)
  if (!nzchar(rule)) return("")
  switch(rule, ".>0" = "The form requires a value greater than zero.",
    ".>=0" = "The form allows zero or a positive value.",
    ".>0and.<11" = "The form allows 1 through 10 samples.",
    ".>=0and.<=${no_seeds_planted}" = "The form allows 0 through the number of seeds sown, inclusive.",
    stop("Untranslated form constraint for ", q$name, call. = FALSE))
}

question_rule <- function(e, field) {
  roles <- form_roles(e, field)
  tlv_assert(length(roles) > 0L, paste("Missing dictionary source question", field))
  rules <- vapply(names(roles), function(season) {
    q <- roles[[season]]
    crops <- form_crops(e, season, q)
    crop_text <- if (length(crops) == length(unique(e$entries$species_group))) "all eight crop groups" else readable_list(crops)
    gates <- c(vapply(q$ancestors, function(a) a$relevant, ""), q$relevant)
    controllers <- setdiff(refs(paste(gates, collapse = " ")), c("stage", "crop_species"))
    count_conditions <- vapply(controllers, function(name) {
      controller <- e$roles[[season]][[name]]
      exact_rule <- paste0("${", name, "}>0")
      tlv_assert(name %in% names(sample_counts) && controller$type == "integer" &&
        exact_rule %in% gsub("[[:space:]]", "", gates), paste("Untranslated sample count condition", field, name))
      if (gsub("[[:space:]]", "", controller$constraint) == ".>0and.<11") {
        return(paste0("The form requests 1 through 10 ", sample_counts[[name]], "."))
      }
      paste0("This sample group opens when the requested number of ", sample_counts[[name]], " is greater than zero.")
    }, "")
    join_text(sentence(paste("Covers", crop_text, "at the", stage_title[[q$stage]])),
      paste(unique(count_conditions), collapse = " "), source_constraint(q),
      if (tolower(q$required) == "true" && !nzchar(q$constraint)) "The form requires an answer when the question applies." else "",
      if (grepl("^select_one ", q$type)) "One response may be selected." else "")
  }, "")
  list(logic = group_seasons(rules), roles = roles)
}

source_pointer <- function(roles) {
  paths <- vapply(roles, function(q) paste0(q$table, ".", q$name), "")
  paste(vapply(unique(unname(paths)), function(path) {
    seasons <- names(paths)[paths == path]
    if (identical(seasons, names(INPUTS))) path else paste0(path, " (", season_phrase(seasons), ")")
  }, ""), collapse = " | ")
}

choice_rule <- function(e, question) {
  x <- e$tables$choice_availability
  x <- x[x$question == question & x$offered, , drop = FALSE]
  sets <- split(x$option, paste(x$season, x$species_group, sep = "|"))
  if (length(unique(lapply(sets, sort))) <= 1L) return("")
  rules <- lapply(sort(unique(x$species_group)), function(crop) {
    z <- x[x$species_group == crop, , drop = FALSE]
    by_season <- split(z$option, z$season)
    formatted <- vapply(by_season, function(opts) paste(sort(opts), collapse = ", "), "")
    if (length(unique(formatted)) == 1L) return(list(text = paste0("options are ", formatted[[1L]], "."), crop = crop))
    shared <- Reduce(intersect, by_season)
    # Base choices and only the additional labels by season keep this readable.
    extra <- vapply(by_season, function(opts) paste(sort(setdiff(opts, shared)), collapse = ", "), "")
    names(extra) <- paste0("S", names(extra))
    extra <- extra[nzchar(extra)]
    additions <- vapply(unique(unname(extra)), function(value) {
      paste0(season_phrase(names(extra)[extra == value]), " also offer ", value, ".")
    }, "")
    list(text = paste(c(paste0("options common to all applicable seasons are ", paste(sort(shared), collapse = ", "), "."), additions), collapse = " "), crop = crop)
  })
  text <- vapply(rules, `[[`, "", "text")
  crops <- vapply(rules, `[[`, "", "crop")
  paste(vapply(unique(text), function(opts) paste0("For ", readable_list(crops[text == opts]), ", ", opts), ""), collapse = " ")
}

dictionary_entry <- function(description, logic = "", source = "", notes = "", choices = NULL) {
  list(description = description, logic = logic, source = source, notes = notes, choices = choices)
}

key_entries <- function() list(
  season = dictionary_entry("Number of the study season in which the batch, bed or assessment was recorded.", "Season codes 1, 2 and 3 follow the study's chronological sequence.", "Seasonal XLSForm and export identity"),
  location = dictionary_entry("Name of the study site where the batch was sown or the field bed was assessed.", source = "maintable.plot"),
  species_group = dictionary_entry("Crop group used to identify the entry and select its assessment questions.", source = "maintable.crop_species"),
  entry_id = dictionary_entry("Unique identifier for a crop entry within the study roster.", "Join to entries.entry_id for its recorded name and display label.", "Crop group and crop_variety.csv name"),
  entry_name = dictionary_entry("Entry name or accession designation used in the survey records.", source = "crop_variety.csv name"),
  entry_label = dictionary_entry("Display label for the entry as defined in the survey choice list.", source = "crop_variety.csv label"),
  environment_id = dictionary_entry("Identifier for a site in a particular study season.", "Each distinct combination of location and season has one identifier.", "location and season"),
  block = dictionary_entry("Field block number within a site and season.", "Interpret the number within environment_id. Entries were assigned to beds again each season.", "maintable.crop_variety_rep"),
  bed_id = dictionary_entry("Identifier for the field bed allocated to an entry within one site, season and block.", "Join to field_units.bed_id. The identifier links assessments of the same bed within that season.", "environment_id, entry_id and block"),
  batch_id = dictionary_entry("Identifier for a germination batch for one entry at one site in one season.", "Join to germination_batches.batch_id. A batch is linked to the three field beds for that entry, site and season.", "environment_id and entry_id"),
  sample_id = dictionary_entry("Unique identifier for an individual organ or plant record in this sampling table.", "Use the table's sample identifier to distinguish repeats. Cross-stage records identify separate samples.", "Season, source repeat table and source repeat identifier"),
  sample_position = dictionary_entry("Recorded position of the sample within its repeat group.", "For seeds the position is within the sampled fruit. For the other samples it is within the bed and assessment. The position is a record index.", "XLSForm repeat position"),
  parent_fruit_id = dictionary_entry("Identifier for the sampled pumpkin fruit that supplied the seed observation or summary.", "Join to seed_bearing_unit_samples.sample_id.", "Parent fruit record in pod_frt_slq_seed_details")
)

measurement_descriptions <- c(
  leaf_length_cm = "Length of the sampled leaf, leaflet or leaf blade.",
  leaf_width_cm = "Width of the sampled leaf, leaflet or leaf blade.",
  stalk_length_cm = "Length of the sampled inflorescence stalk.",
  fruit_slq_length_cm = "Length of the fruit or silique sampled during the fruit assessment.",
  fruit_slq_width_cm = "Width of the fruit or silique sampled during the fruit assessment.",
  fruit_slq_mass_g = "Mass of the fruit sampled at maturity during the fruit assessment.",
  pod_length_cm = "Length of the pod sampled in the pod measurement group.",
  pod_width_cm = "Width of the pod sampled in the pod measurement group.",
  pods_per_peduncle = "Number of pods on the sampled peduncle.",
  reproductive_units_per_plant = "Number of fruits or pods on the sampled plant.",
  laterals_per_plant = "Number of lateral shoots on the sampled pumpkin plant.",
  main_vine_length_cm = "Length of the main vine on the sampled pumpkin plant.",
  plant_height_cm = "Height of the sampled plant.",
  plant_breadth_cm = "Breadth or diameter of the sampled plant.",
  primary_branches_per_plant = "Number of primary branches on the sampled plant.",
  fruit_length_cm = "Length of the sampled pumpkin fruit used for seed assessment.",
  fruit_width_cm = "Width of the sampled pumpkin fruit used for seed assessment.",
  fruit_mass_g = "Mass at maturity of the sampled pumpkin fruit used for seed assessment.",
  seeds_per_reproductive_unit = "Number of seeds in the sampled pod, silique or fruit.",
  seed_length_cm = "Length of an individual seed from a sampled pumpkin fruit.",
  seed_width_cm = "Width of an individual seed from a sampled pumpkin fruit.")

measurement_note <- function(variable) {
  if (variable == "leaf_length_cm") return(paste("The form specifies a leaflet for Cowpea and Spider plant and a leaf blade for African Nightshade.",
    "Amaranth was measured on the sixth or eighth leaf. Jute mallow was measured at 50% flowering.",
    "For Ethiopian kales, the length question refers to the leaf."))
  if (variable == "leaf_width_cm") return(paste("The form specifies a leaflet for Cowpea and Spider plant and a leaf blade for African Nightshade and Ethiopian kales.",
    "Amaranth was measured on the sixth or eighth leaf. Jute mallow was measured at 50% flowering."))
  if (variable %in% c("plant_height_cm", "plant_breadth_cm")) return("For Jute mallow the form specifies measurement at 50% flowering.")
  if (variable %in% c("seed_length_cm", "seed_width_cm", "pod_width_cm")) return("Centimetres are the confirmed measurement unit. The source field was labelled in millimetres and the recorded numbers are retained as centimetres.")
  if (variable == "reproductive_units_per_plant") return("The form specifies fruits for African Nightshade and pods for Cowpea and Crotalaria.")
  if (variable == "seeds_per_reproductive_unit") return("The sampled organ is a Crotalaria pod, Ethiopian kales silique or Pumpkin fruit.")
  ""
}

field_descriptions <- c(
  growth_habit = "Observed growth form of the plant, such as erect, twining or prostrate.",
  spines = "Recorded presence and length category of spines on stems and leaves.",
  stem_shape = "Observed shape category of the stem.", tendril = "Recorded presence or absence of tendrils.",
  plant_type = "Plant form classified by its upright or spreading habit.",
  branching_index = "Branching category describing branch abundance or distribution along the stem.",
  lodging = "Observed severity of plant lodging.", leaf_color = "Observed colour category of the leaf.",
  leaf_shape = "Observed shape category of the leaf or leaflet.", leaf_division = "Observed pattern of division of the leaf blade.",
  leaf_blade_lobes = "Degree of lobing of the leaf blade.",
  date_first_flower = "Calendar date of first flower emergence. In Pumpkin the event is emergence of the first female flower.",
  date_50_flowering = "Calendar date at which 50% flowering was recorded in the bed.",
  flower_branching_habit = "Degree of branching of the flowering stalk.", flowering_time = "Recorded time-of-day category for flowering.",
  sex_type = "Sex expression category recorded during flowering assessment.",
  fruiting_date = "Calendar date on which 50% of plants bore pods, siliques or fruits, according to the crop.",
  maturity_date = "Calendar date on which pods, siliques or fruits had changed colour in more than 50% of the plants.",
  first_harvest_date = "Calendar date of the first harvest. For Pumpkin the form specifies harvest at the commercial stage.",
  last_harvest_date = "Calendar date of the last recorded harvest.",
  fruit_set = "Observer's rating of fruit set.", fruit_shape = "Observed fruit shape category.",
  fruit_surface = "Observed surface texture or relief of the fruit exterior.",
  fruit_lb_ratio = "Visual category of fruit length relative to breadth.",
  fruit_curvature = "Observed fruit curvature or curved shape category.",
  fruit_color_dist = "Observed pattern of colour distribution across the fruit surface.",
  fruit_color_phy_ripe = "Observed fruit colour at physiological ripeness.",
  fruit_flavor = "Recorded fruit flavour category.", silique_shattering = "Observed degree of silique shattering.",
  pod_shattering = "Observed degree of pod shattering.", seed_shattering = "Observed degree of seed shattering.",
  seed_shape = "Observed seed shape category.", eye_color = "Recorded colour of the seed eye, including the category for an absent eye.",
  fruit_rib_shape = "Shape of the fruit ribs observed in cross-section.",
  flesh_color = "Observed colour of the fruit flesh.", flesh_moisture = "Observer's rating of fruit-flesh moisture.",
  flesh_flavor = "Recorded flavour category of the fruit flesh.", flesh_texture = "Observed texture category of the fruit flesh.",
  seed_size = "Seed size class with approximate dimensions in the response labels.",
  seed_wt_1000 = "Mass of 1,000 seeds from the bed's post-harvest assessment.")

field_entry <- function(e, variable) {
  source <- question_rule(e, variable)
  rule <- source$logic
  choices <- NULL
  notes <- ""
  availability <- e$tables$choice_availability
  if (any(availability$question == variable)) {
    offered <- unique(availability$option[availability$question == variable & availability$offered])
    in_form_order <- unique(unlist(lapply(source$roles, function(q) options_for(e, q$season, q)$label)))
    choices <- intersect(in_form_order, offered)
    notes <- choice_rule(e, variable)
    old_type <- e$definitions[[paste0("field_units::", variable)]]$type
    if (grepl("ordered descriptor", old_type, fixed = TRUE)) {
      notes <- join_text(notes, paste0("Ordered levels are ", paste(setdiff(choices, "Mixture"), collapse = ", "), "."),
        if ("Mixture" %in% choices) "Mixture is a separate category." else "")
    }
  }
  rule <- join_text(rule, switch(variable,
    growth_habit = "The Other (specify) response opens the growth-habit text question.",
    leaf_shape = "The Other response opens the leaf-shape text question.",
    fruit_shape = "The Other (specify) response opens the fruit-shape text question.",
    flesh_texture = "The specification question references the Other (specify) response across separate seed and fruit assessments. Interpret specification availability using field_question_status.",
    ""))
  notes <- join_text(notes, switch(variable,
    seed_size = "The class labels contain approximate sizes. Treat these as ordered categories and keep Mixture separate from the order.",
    branching_index = "Categories describe both abundance and distribution. Treat them as categories.",
    fruit_lb_ratio = "The value is a categorical assessment. Continuous dimension ratios appear in the relevant sample tables.",
    sex_type = "The values are observer-recorded categories.", ""))
  dictionary_entry(field_descriptions[[variable]], rule, source_pointer(source$roles), notes, choices)
}

germination_entries <- function() list(
  sowing_date = dictionary_entry("Calendar date on which the seeds in the germination batch were sown.", source = "germination.sowing_date"),
  seeds_sown = dictionary_entry("Number of seeds sown in the germination batch.", "The batch must have a positive seed count for fraction and threshold calculations.", "germination.no_seeds_planted"),
  first_day_declared = dictionary_entry("Number of days from sowing to first germination as entered in the questionnaire.", "The form allows zero or a positive value.", "germination.days_sow_first_gen", "Compare with first_positive_curve_day for the value derived from the observation series."),
  last_day_declared = dictionary_entry("Number of days from sowing to last germination as entered in the questionnaire.", "The form allows zero or a positive value. This value sets the number of daily observation records requested by the form.", "germination.days_sow_last_gen"),
  first_positive_curve_day = dictionary_entry("First recorded day by which at least one seed in the batch had germinated.", "Select the earliest day with a positive cumulative germination count. Undefined when no germination was recorded.", "germination_days.day and cumulative_germinated"),
  last_positive_curve_day = dictionary_entry("Last recorded day ending an interval in which at least one additional seed germinated.", "Select the latest day with a positive increment. Undefined when no germination was recorded.", "germination_days.day and new_germinated"),
  last_recorded_day = dictionary_entry("Day after sowing of the final recorded observation for the batch.", "Take the greatest recorded day for the batch.", "germination_days.day", "The form records observations through the declared last germination day. The available window describes recorded germination only."),
  n_recorded_days = dictionary_entry("Number of daily germination records available for the batch.", "Count the recorded intervals for the batch.", "germination_days.day"),
  complete_daily_grid = dictionary_entry("Whether the observation series contains every day from day 1 through the declared last germination day.", "TRUE when all and only the expected day positions are present. FALSE when the day positions differ.", "germination_days.day and germination_batches.last_day_declared"),
  first_day_disagrees = dictionary_entry("Whether the declared first germination day differs from the first positive day in the observation series.", "TRUE if the two values differ and FALSE if they agree. Undefined when either value is missing.", "first_day_declared and first_positive_curve_day"),
  last_day_disagrees = dictionary_entry("Whether the declared last germination day differs from the last day with a positive increment.", "TRUE if the two values differ and FALSE if they agree. Undefined when either value is missing.", "last_day_declared and last_positive_curve_day"),
  final_recorded_germinated = dictionary_entry("Total number of seeds recorded as germinated by the batch's final observation.", "Take the cumulative count at last_recorded_day.", "germination_days.cumulative_germinated"),
  final_recorded_fraction = dictionary_entry("Proportion of seeds sown that had germinated by the batch's final observation.", "Divide final_recorded_germinated by seeds_sown. The value ranges from 0 to 1.", "final_recorded_germinated and seeds_sown", "The denominator includes every seed sown. Interpretation is limited to the recorded observation window."),
  mean_recorded_germination_day = dictionary_entry("Mean day of recorded germination among the seeds that germinated during observation.", "Multiply each observation day by the number of new germinations in its interval. Sum those products and divide by final_recorded_germinated. Undefined when the batch recorded zero germinations.", "germination_days.day and new_germinated", "Each event is assigned to its interval's closing day for this summary."),
  observed_germination_span_days = dictionary_entry("Elapsed days from the first to the last observation interval with new germination.", "Subtract first_positive_curve_day from last_positive_curve_day. Zero indicates a single interval with germination. Undefined when no germination was recorded.", "first_positive_curve_day and last_positive_curve_day"),
  declared_germination_span_days = dictionary_entry("Elapsed days between the two germination days entered in the questionnaire.", "Subtract first_day_declared from last_day_declared.", "first_day_declared and last_day_declared"),
  synchrony_z = dictionary_entry("Probability that two distinct seeds drawn at random from the recorded germinants germinated in the same observation interval.", "Count all unordered pairs of germinants that share an interval and divide by the number of unordered pairs of recorded germinants. Undefined with fewer than two germinants.", "germination_days.new_germinated", "Ranges from 0 (no pair shares an interval) to 1 (all germinants share one interval). If two seeds germinated in one interval and one in another, one of the three possible pairs shares an interval, giving 1/3."),
  daily_event_entropy = dictionary_entry("Shannon entropy of recorded germination across observation intervals.", "For each interval with new germination, divide its new count by final_recorded_germinated to obtain p. Sum the terms -p × ln(p) across those intervals, using natural logarithms. Undefined when no germination was recorded.", "germination_days.new_germinated and germination_batches.final_recorded_germinated", "Zero means all recorded germination occurred in one interval. Larger values reflect a less concentrated distribution of events among intervals."),
  day = dictionary_entry("Day after sowing at the end of the recorded germination interval.", "Daily repeats are numbered from day 1 through last_day_declared.", "germination_details.day_position"),
  interval_start_day = dictionary_entry("Day after sowing at the start of the recorded germination interval.", "Use the preceding observation day or 0 for the first interval. The start is excluded and the end is included.", "germination_details.day_position"),
  cumulative_germinated = dictionary_entry("Number of seeds that had germinated by the end of the recorded interval.", "The form allows 0 through the number of seeds sown. Counts are cumulative and can stay constant or increase over time.", "germination_details.no_germinated"),
  new_germinated = dictionary_entry("Number of additional seeds recorded as germinated during the interval.", "Subtract the preceding cumulative count from the current count. Use a cumulative count of zero at sowing.", "cumulative_germinated ordered by day"),
  at_risk_at_interval_start = dictionary_entry("Number of seeds sown that had yet to be recorded as germinated when the interval began.", "Subtract the preceding cumulative count from seeds_sown. For the first interval use seeds_sown.", "germination_batches.seeds_sown and cumulative_germinated"),
  interval_germination_fraction = dictionary_entry("Proportion of seeds still ungerminated at the interval start that germinated during the interval.", "Divide new_germinated by at_risk_at_interval_start. Undefined if no seeds remain at the interval start.", "new_germinated and at_risk_at_interval_start"))

threshold_entry <- function(variable) {
  parts <- strsplit(variable, "_", fixed = TRUE)[[1L]]
  target <- paste0(sub("^t", "", parts[1L]), "% of ",
    if (parts[2L] == "sown") "all seeds sown" else "the seeds recorded as germinated by the final observation")
  group <- paste(parts[1:2], collapse = "_")
  inputs <- paste("germination_days.day and cumulative_germinated with",
    if (parts[2L] == "sown") "germination_batches.seeds_sown" else "germination_batches.final_recorded_germinated")
  if (parts[3L] == "status") {
    choices <- c("reached", if (parts[2L] == "recorded") "undefined_no_events" else "unreached")
    return(dictionary_entry(paste0("Whether recorded germination reached ", target, "."),
      join_text("Reached means at least one observation attained the target.",
        if (parts[2L] == "recorded") "The code undefined_no_events means no germination was recorded, so the conditional target has no denominator." else "Unreached means the available series ended below the target."),
      inputs, choices = choices))
  }
  left <- parts[3L] == "left"
  dictionary_entry(paste0(if (left) "Start" else "End", " of the first observation interval in which germination reached ", target, "."),
    paste(if (left) "Use the previous observation day, or day 0 when the target was reached in the first interval." else "Use the first day with a cumulative count at or above the target.",
      "The endpoint is missing when", paste0(group, "_status"), "differs from reached."), inputs,
    "The crossing is known only to lie after the start and on or before the end of the interval.")
}

duration_entries <- function() {
  endpoints <- list(
    first_to_50_flowering_days = c("date_first_flower", "date_50_flowering", "first flower emergence", "50% flowering"),
    flowering50_to_fruiting50_days = c("date_50_flowering", "fruiting_date", "50% flowering", "50% of plants bearing pods, siliques or fruits"),
    fruiting50_to_maturity_days = c("fruiting_date", "maturity_date", "50% of plants bearing pods, siliques or fruits", "recorded maturity"),
    first_flower_to_maturity_days = c("date_first_flower", "maturity_date", "first flower emergence", "recorded maturity"),
    first_flower_to_first_harvest_days = c("date_first_flower", "first_harvest_date", "first flower emergence", "first harvest"),
    maturity_to_first_harvest_days = c("maturity_date", "first_harvest_date", "recorded maturity", "first harvest"),
    recorded_harvest_span_days = c("first_harvest_date", "last_harvest_date", "first harvest", "last recorded harvest"))
  lapply(endpoints, function(p) dictionary_entry(paste0("Calendar days from ", p[3L], " to ", p[4L], " in the same bed."),
    paste0("Subtract ", p[1L], " from ", p[2L], ". The interval is missing when either event date is unavailable.",
      if (p[1L] != "maturity_date") " The resulting interval must be zero or positive." else ""),
    paste0("field_units.", p[1:2], collapse = " and "), join_text(
      if (p[1L] == "date_first_flower") "For Pumpkin, first flower means the first female flower." else "",
      if (p[2L] == "maturity_date" || p[1L] == "maturity_date") "Maturity marks organ colour change in more than 50% of plants." else "",
      if (p[2L] == "first_harvest_date") "For Pumpkin, first harvest is at the commercial stage." else "",
      if (p[1L] == "maturity_date") "A negative value indicates that the first harvest preceded the recorded maturity date." else "")))
}

sample_entry <- function(e, entity, variable) {
  spec <- sample_specs()[[entity]]
  field <- names(spec$vars)[match(variable, spec$vars)]
  if (!is.na(field)) {
    rule <- question_rule(e, field)
    return(dictionary_entry(measurement_descriptions[[variable]], rule$logic,
      source_pointer(rule$roles), measurement_note(variable)))
  }
  if (variable == "seeds_per_kg_fruit") return(dictionary_entry(
    "Number of seeds per kilogram of the same sampled whole pumpkin fruit.",
    "Multiply the fruit's seed count by 1,000 and divide by its mass in grams. Missing if either value is absent or mass is zero or negative.",
    "seeds_per_reproductive_unit and fruit_mass_g", "A measure per unit of fruit mass for an individual fruit."))
  pairs <- list(leaf = c("leaf_length_cm", "leaf_width_cm", "leaf, leaflet or blade"),
    fruit_slq = c("fruit_slq_length_cm", "fruit_slq_width_cm", "fruit or silique"),
    pod = c("pod_length_cm", "pod_width_cm", "pod"), plant = c("plant_height_cm", "plant_breadth_cm", "plant"),
    seed_bearing_unit = c("fruit_length_cm", "fruit_width_cm", "pumpkin fruit"),
    seed = c("seed_length_cm", "seed_width_cm", "pumpkin seed"))
  p <- pairs[[entity]]
  tlv_assert(!is.null(p) && grepl("_ratio$|_rectangle_proxy_cm2$", variable), paste("Undocumented sample measure", variable))
  area <- endsWith(variable, "_rectangle_proxy_cm2")
  dictionary_entry(if (area) paste0("Rectangular size index of the sampled ", p[3L], ", calculated as length multiplied by width.") else
    paste0(if (entity == "plant") "Height divided by breadth" else "Length divided by width", " of the same sampled ", p[3L], "."),
    paste0("Use ", p[1L], if (area) " multiplied by " else " divided by ", p[2L],
      " for the same sample. Both measurements must be available and ", p[2L], " must be positive."),
    paste(p[1:2], collapse = " and "), if (area) "The product expresses size as the area of a rectangle with the recorded dimensions." else "")
}

summary_entry <- function(e, table, variable) {
  suffix <- sub("^.*_(n_valid|mean|median|sd|min|max|q1|q3|iqr)$", "\\1", variable)
  base <- sub(paste0("_", suffix, "$"), "", variable)
  entity <- if (table == "seed_fruit_summary") "seed" else sub("_summary$", "", table)
  fruit <- table == "seed_fruit_summary"
  bed_seed <- table == "seed_summary"
  sample <- sample_entry(e, entity, base)
  source <- paste0(entity, "_samples.", base)
  grain <- if (fruit) "within the sampled fruit" else "within the seasonal field bed"
  measures <- c(leaf_length_cm = "leaf, leaflet or leaf-blade length", leaf_width_cm = "leaf, leaflet or leaf-blade width",
    stalk_length_cm = "inflorescence stalk length", fruit_slq_length_cm = "fruit or silique length",
    fruit_slq_width_cm = "fruit or silique width", fruit_slq_mass_g = "fruit mass at maturity",
    pod_length_cm = "pod length", pod_width_cm = "pod width", pods_per_peduncle = "pod count per peduncle",
    reproductive_units_per_plant = "fruit or pod count per plant", laterals_per_plant = "pumpkin lateral shoot count per plant",
    main_vine_length_cm = "pumpkin main vine length", plant_height_cm = "plant height", plant_breadth_cm = "plant breadth or diameter",
    primary_branches_per_plant = "primary branch count per plant", fruit_length_cm = "length of the sampled pumpkin fruit",
    fruit_width_cm = "width of the sampled pumpkin fruit", fruit_mass_g = "mass at maturity of the sampled pumpkin fruit",
    seeds_per_reproductive_unit = "seed count per sampled pod, silique or fruit", seed_length_cm = "seed length",
    seed_width_cm = "seed width", seeds_per_kg_fruit = "seed count per kilogram of whole sampled pumpkin fruit",
    plant_height_breadth_ratio = "plant height-to-breadth ratio", leaf_length_width_ratio = "leaf, leaflet or blade length-to-width ratio",
    fruit_slq_length_width_ratio = "fruit or silique length-to-width ratio", pod_length_width_ratio = "pod length-to-width ratio",
    fruit_length_width_ratio = "pumpkin fruit length-to-width ratio", seed_length_width_ratio = "pumpkin seed length-to-width ratio",
    leaf_rectangle_proxy_cm2 = "rectangular size index of the leaf, leaflet or blade", pod_rectangle_proxy_cm2 = "rectangular pod size index",
    fruit_slq_rectangle_proxy_cm2 = "rectangular fruit or silique size index", fruit_rectangle_proxy_cm2 = "rectangular pumpkin fruit size index",
    seed_rectangle_proxy_cm2 = "rectangular pumpkin seed size index")
  measure <- measures[[base]]
  subject <- if (bed_seed) "fruit-level seed measurements" else "sample measurements"
  statistic <- c(n_valid = "Number of nonmissing values for", mean = "Arithmetic mean of", median = "Median of",
    sd = "Sample standard deviation of", min = "Minimum of", max = "Maximum of", q1 = "25th percentile of",
    q3 = "75th percentile of", iqr = "Interquartile range of")[[suffix]]
  label <- paste0(statistic, " ", measure, " ", grain, ".")
  if (bed_seed) {
    label <- paste0(statistic, " fruit-level ", measure, " across sampled fruits in the bed.")
    source <- paste0("seed_fruit_summary.", base, "_mean")
  }
  operation <- switch(suffix, n_valid = paste0("Count nonmissing ", subject, "."), mean = paste0("Sum the nonmissing ", subject, " and divide by their number."),
    median = "Take the middle value of the ordered observations. Average the two middle values for an even count.",
    sd = "Compute the sample standard deviation with a denominator of n minus 1.",
    min = "Take the smallest valid value.", max = "Take the largest valid value.",
    q1 = "Compute the 25th percentile by linear interpolation using quantile type 7.",
    q3 = "Compute the 75th percentile by linear interpolation using quantile type 7.",
    iqr = "Subtract the 25th percentile from the 75th percentile. Both use linear interpolation (type 7).")
  minimum <- if (suffix %in% c("sd", "q1", "q3", "iqr")) "Requires at least two valid observations." else
    if (suffix != "n_valid") "Requires at least one valid observation." else "Zero indicates that no valid value contributed to this statistic in a represented group."
  direct_field <- if (entity == "stalk") "stalk_length" else if (base == "laterals_per_plant") "no_of_laterals" else if (base == "main_vine_length_cm") "main_vine_length" else ""
  notes <- if (bed_seed) "Each sampled fruit contributes one value. In Season 1 this is the direct fruit-level value. In Seasons 2 and 3 it is the mean across the seeds measured in that fruit." else ""
  if (fruit || nzchar(direct_field)) {
    if (fruit) {
      extra <- if (base == "seed_length_cm") "frt_sample_seed_length_mm" else if (base == "seed_width_cm") "frt_sample_seed_width_mm" else "frt_sample_seed_length_mm and frt_sample_seed_width_mm"
      source <- paste0(source, " (Seasons 2 and 3) | pod_frt_slq_seed_details.", extra, " (Season 1)")
      direct <- "Season 1 supplied one reported seed dimension value per sampled fruit."
      if (base == "seed_length_width_ratio") direct <- paste(direct, "The direct fruit-level ratio uses those paired length and width values.")
      if (base == "seed_rectangle_proxy_cm2") direct <- paste(direct, "The direct fruit-level size index multiplies those paired length and width values.")
    } else {
      q <- question_rule(e, direct_field)
      source <- paste(source, "(Seasons 2 and 3) |", source_pointer(q$roles))
      direct <- "Season 1 supplied a direct bed value for this measure."
    }
    notes <- paste(direct, if (suffix == "mean") "The mean column stores that reported value in Season 1." else "This statistic is missing for the direct Season 1 measure because individual measurements were not recorded.")
  }
  dictionary_entry(label, join_text(operation, minimum,
    if (!fruit && !bed_seed) sample$logic else "", if (nzchar(direct_field)) q$logic else ""),
    source, join_text(notes, sample$notes))
}

table_specific_entry <- function(e, table, variable) {
  if (variable == "measurement_basis") {
    basis <- switch(table,
      stalk_summary = c(direct_S1_aggregate = "Season 1 reported stalk length for the bed", repeated_samples = "individual stalk measurements summarised within the bed"),
      plant_reproductive_summary = c(S1_direct_architecture_plus_repeated_reproductive_count = "Season 1 direct pumpkin lateral count and vine length, with repeated reproductive counts where applicable", repeated_samples = "individual plant measurements summarised within the bed"),
      seed_fruit_summary = c(direct_value_per_sampled_fruit = "Season 1 direct seed dimension value for the fruit", individual_seeds_within_sampled_fruit = "measurements of individual seeds within the fruit"),
      seed_summary = c(equal_fruit_weight_direct_S1_values = "equal weight per fruit using the Season 1 direct values", equal_fruit_weight_of_within_fruit_means = "equal weight per fruit using the mean of the seeds measured within each fruit"))
    return(dictionary_entry("Measurement basis used to produce the summary in this row.",
      paste(paste0(names(basis), " means ", basis, "."), collapse = " "),
      "Seasonal measurement design and summary inputs", choices = names(basis)))
  }
  colours <- c(stem_color = "stem colour", leaf_blade_color = "upper leaf-blade colour",
    stalk_color = "inflorescence stalk colour", flower_color = "flower colour", fruit_color = "fruit colour",
    silique_color = "silique colour before drying", pod_color = "fresh pod colour", seed_color = "seed colour")
  colour_names <- paste0(names(colours), " = ", colours, collapse = ". ")
  trigger_fields <- c(os_growth_habit = "growth_habit", os_leaf_shape = "leaf_shape", os_fruit_shape = "fruit_shape", os_flesh_texture = "flesh_texture")
  if (table == "other_specifications") {
    trigger_text <- vapply(names(trigger_fields), function(name) {
      q <- form_roles(e, name)[[1L]]
      m <- regmatches(q$relevant, regexec("^\\$\\{([^}]+)\\}\\s*=\\s*'([^']+)'$", q$relevant, perl = TRUE))[[1L]]
      tlv_assert(length(m) == 3L && m[2L] == trigger_fields[[name]], paste("Untranslated specification trigger", name))
      controller <- e$roles[[q$season]][[m[2L]]]
      options <- options_for(e, q$season, controller)
      answer <- options$label[match(m[3L], options$name)]
      tlv_assert(!is.na(answer), paste("Unresolved specification trigger label", name))
      paste0(name, " is relevant when ", m[2L], " is ", answer, ".")
    }, "")
    return(dictionary_entry(if (variable == "question") "Identifier of the questionnaire's follow-up text field." else "Free-text description entered after selecting an Other response.",
      paste(trigger_text, collapse = " "), "vegetative.os_growth_habit and os_leaf_shape | fruit.os_fruit_shape and os_flesh_texture",
      "The flesh-texture controller is in the seed assessment, while its text field is in the fruit assessment. This table contains no recorded text responses.",
      if (variable == "question") names(trigger_fields) else NULL))
  }
  entries <- list(
    assessment_coverage = list(
      stage = dictionary_entry("Field assessment stage for which bed coverage is reported.", source = "maintable.stage"),
      present = dictionary_entry("Whether a field assessment record exists for the bed and stage.", "TRUE indicates a recorded assessment. FALSE indicates that no record exists.", "Field assessment records"),
      expected = dictionary_entry("Whether the seasonal form includes the stage for the bed's crop.", "TRUE for the five field stages except the fruit assessment for Amaranth, where it is FALSE.", "XLSForm stage relevance")),
    field_question_status = list(
      question = dictionary_entry("XLSForm identifier of the field being classified for the bed.", "Includes parent-level questions and fields that changed between direct entry and calculation across seasons.", "XLSForm survey.name"),
      status = dictionary_entry("Availability and response status of a field for the bed and season.", paste(
        "observed_valid means an applicable question has a valid recorded answer. asked_unanswered means the question applied and the answer is missing.",
        "structural_not_applicable means the question's relevance conditions were unmet. stage_not_applicable means the stage was outside the crop's assessment design.",
        "question_not_in_season_form means the field was absent from that form. source_calculated_field means the source form generated a value instead of asking for direct entry.",
        "source_control_limitation identifies the Pumpkin flesh-texture specification controlled from a separate assessment."),
        "Seasonal XLSForm survey and field assessment records")),
    categorical_answers = list(
      question = dictionary_entry("Identifier of the colour question that allows multiple selections.", sentence(colour_names), "XLSForm survey.name"),
      selection_set = dictionary_entry("Response labels selected together for one colour question in the bed.",
        "Parse the text as a JSON array to recover the labels in questionnaire order. The value is missing when an applicable question was unanswered. Join by question, season and species_group to the offered options in choice_availability.",
        "Seasonal XLSForm choices and recorded multiple selections",
        "The Choices column lists individual labels. The allowable combinations depend on the crop, question and season. For Ethiopian kales and Pumpkin, seed_color refers to primary seed-coat colour."),
      n_selected = dictionary_entry("Number of labels selected for this multiple-selection response.", "Count the labels in selection_set. Missing when the question was unanswered.", "categorical_answers.selection_set")),
    categorical_selections = list(
      question = dictionary_entry("Identifier of the multiple-selection colour question associated with the option.", sentence(colour_names), "XLSForm survey.name"),
      option = dictionary_entry("One response label offered for the bed's colour question.", "Rows represent options permitted for this question, crop and season. Join by question, option, season and species_group to choice_availability after adding the bed context from field_units.", "Seasonal XLSForm choices and choice filters"),
      selected = dictionary_entry("Whether the offered response label was selected in the bed's colour response.", "TRUE means selected. FALSE means offered and unselected in a recorded answer. Missing means the applicable question was unanswered. An unoffered option has no indicator row.", "categorical_answers.selection_set")),
    choice_availability = list(
      question = dictionary_entry("XLSForm identifier of a categorical assessment question.", source = "XLSForm survey.name"),
      option = dictionary_entry("Response label whose availability is described for the question, crop and season.", "Includes labels offered in at least one form for the question. Use offered to determine whether the label is available in this combination.", "XLSForm choices.label"),
      question_applicable = dictionary_entry("Whether the categorical question applies to the crop in the indicated season.", "TRUE when the question and its stage apply. FALSE when they are outside the form's assessment design for the crop.", "Seasonal XLSForm relevance"),
      offered = dictionary_entry("Whether the form offered the response label for the question, crop and season.", "TRUE requires an applicable question and an option permitted by the choice list and its filters. FALSE indicates that the option was unavailable for that combination.", "Seasonal XLSForm relevance and choice_filter")))
  value <- entries[[table]][[variable]]
  tlv_assert(!is.null(value), paste("No reader-facing definition for", table, variable))
  value
}

public_entry <- function(e, table, variable, keys, germination, durations) {
  if (variable %in% names(keys)) return(keys[[variable]])
  if (table %in% c("germination_batches", "germination_days")) {
    if (grepl("^t(10|50|90)_", variable)) return(threshold_entry(variable))
    tlv_assert(variable %in% names(germination), paste("Missing germination definition", variable))
    return(germination[[variable]])
  }
  if (table == "field_units") {
    if (variable %in% names(field_descriptions)) return(field_entry(e, variable))
    if (variable %in% names(durations)) return(durations[[variable]])
    if (endsWith(variable, "_das")) {
      source <- sub("_das$", "", variable)
      base <- field_entry(e, source)
      return(dictionary_entry(paste("Elapsed calendar days from batch sowing to the event recorded in", paste0(source, "."), base$description),
        paste("Subtract germination_batches.sowing_date from", paste0(source, "."), "Join the dates using batch_id. Missing when either date is unavailable.", base$logic),
        paste0("field_units.", source, " and germination_batches.sowing_date")))
    }
    if (variable == "seeds_per_g") return(dictionary_entry("Estimated number of seeds in one gram based on the mass of 1,000 seeds.",
      "Divide 1,000 by seed_wt_1000 in grams. Requires a positive measured mass.", "field_units.seed_wt_1000"))
  }
  if (endsWith(table, "_samples")) return(sample_entry(e, sub("_samples$", "", table), variable))
  if (endsWith(table, "_summary") && variable != "measurement_basis") return(summary_entry(e, table, variable))
  table_specific_entry(e, table, variable)
}

public_type <- function(value) {
  if (inherits(value, "Date")) return("Date")
  switch(typeof(value), character = "Text", integer = "Integer", double = "Decimal", logical = "Boolean",
    stop("Unsupported dictionary data type", call. = FALSE))
}

public_inventory <- function(e) {
  sample_names <- c(leaf = "leaf, leaflet or leaf blade", stalk = "inflorescence stalk", fruit_slq = "fruit or silique in the fruit assessment",
    pod = "pod in the pod measurement group", peduncle = "peduncle", plant_reproductive = "plant in the fruit assessment",
    plant = "plant in the seed assessment", seed_bearing_unit = "pod, silique or fruit in the seed assessment", seed = "seed within a sampled pumpkin fruit")
  intro <- list(
    entries = c("Study design", "One study entry", "Primary key referenced by tables carrying entry_id.", "Maps entry identifiers to the crop group, survey name and display label."),
    field_units = c("Study design", "One entry bed per site, season and block", "entry_id to entries. batch_id to germination_batches. Multiple beds link to each batch.", "Contains bed identifiers, assessment dates, single-response descriptors and post-harvest seed mass, with derived timing measures."),
    germination_batches = c("Germination", "One batch per entry, site and season", "entry_id to entries. Parent of germination_days and the three associated field beds.", "Contains sowing information, final recorded germination, timing intervals and within-batch distribution measures."),
    germination_days = c("Germination", "One recorded observation interval per batch", "batch_id to germination_batches. A batch can have multiple interval rows.", "Stores cumulative and new germination counts and the number of seeds still ungerminated at interval start."),
    assessment_coverage = c("Assessment coverage", "One field bed and assessment stage", "bed_id to field_units. Multiple stages per bed.", "Distinguishes a recorded stage assessment from one outside the crop's design."),
    field_question_status = c("Assessment coverage", "One field bed and source field", "bed_id to field_units. Join by bed_id and question to related responses.", "Distinguishes observed values, unanswered questions and reasons a question or field does not provide a directly observed value."),
    categorical_answers = c("Categorical responses", "One field bed and applicable multiple-selection question", "bed_id to field_units. Join by bed_id and question to categorical_selections.", "Preserves the set of colour labels selected together in one response."),
    categorical_selections = c("Categorical responses", "One offered option for a bed and multiple-selection question", "bed_id to field_units. bed_id and question to categorical_answers. Multiple offered options per answer.", "Provides indicators for analysing individual labels within multiple-selection colour responses."),
    choice_availability = c("Categorical responses", "One season, crop group, question and option", "Join using season, species_group, question and option after adding bed context. For sets, first expand the labels to individual options.", "Identifies applicable questions and available labels under each form's choice rules, including offered labels that were never selected."),
    other_specifications = c("Categorical responses", "One recorded Other specification per bed and question", "bed_id to field_units. bed_id and question to field_question_status.", "Holds verbatim text for the questionnaire's conditional specification fields. Zero rows indicate no recorded specifications."),
    seed_fruit_summary = c("Sample summaries", "One sampled pumpkin fruit", "parent_fruit_id to seed_bearing_unit_samples.sample_id. bed_id to field_units.", "Contains direct fruit-level seed dimension values in Season 1 and summaries of individual seed measurements in Seasons 2 and 3."),
    seed_summary = c("Sample summaries", "One field bed with pumpkin fruit-level seed measurements", "bed_id to field_units. One bed summarises multiple rows in seed_fruit_summary.", "Summarises seed dimensions and shape indices across fruits, giving equal weight to each fruit."))
  order <- c("field_units", "germination_batches", "germination_days",
    names(e$tables)[endsWith(names(e$tables), "_samples")], "entries",
    names(e$tables)[endsWith(names(e$tables), "_summary")], names(intro)[5:10])
  tlv_assert(!anyDuplicated(order) && setequal(order, names(e$tables)), "Table guide differs from delivered tables")
  rows <- lapply(order, function(table) {
    info <- e$table_info[[table]]
    item <- intro[[table]]
    if (is.null(item)) {
      entity <- sub("_(samples|summary)$", "", table)
      sample <- sample_names[[entity]]
      item <- if (endsWith(table, "_samples")) c("Individual samples", paste("One sampled", sample),
        paste("bed_id to field_units. Multiple samples per bed.", if (entity == "seed") "parent_fruit_id to seed_bearing_unit_samples.sample_id." else ""),
        paste0("Individual measurements for each sampled ", sample, ".")) else c("Sample summaries", paste("One field bed with", sample, "measurements"),
        paste0("bed_id to field_units. Summarises rows in ", entity, "_samples by bed."),
        paste0("Bed-level statistics for ", sample, " measurements.", if (entity %in% c("stalk", "plant_reproductive")) " Includes applicable direct Season 1 values." else ""))
    }
    data.frame(Domain = item[1L], Table = table, `One row represents` = item[2L], Rows = as.numeric(info$rows),
      `Primary key` = paste(info$primary_key, collapse = " + "), Relationships = trimws(item[3L]), Contents = item[4L], check.names = FALSE)
  })
  bind(rows)
}

excel_sheet_names <- function(tables) {
  samples <- sample_specs()
  aliases <- c(germination_batches = "germination", germination_days = "germination_details",
    setNames(vapply(samples, `[[`, "", "source"), paste0(names(samples), "_samples")))
  sheets <- setNames(tables, tables)
  matched <- intersect(tables, names(aliases))
  sheets[matched] <- aliases[matched]
  tlv_assert(!anyDuplicated(tolower(sheets)) && all(nchar(sheets) <= 31L), "Invalid Excel sheet names")
  sheets
}

use_excel_sheet_names <- function(text, sheets) {
  for (table in names(sheets)[names(sheets) != sheets]) {
    text <- gsub(paste0("\\b", table, "\\b"), sheets[[table]], text, perl = TRUE)
  }
  text
}

dataset_title <- function(root = TLV_ROOT) {
  heading <- readLines(file.path(root, "README.md"), n = 1L, encoding = "UTF-8")
  tlv_assert(length(heading) == 1L && startsWith(heading, "# ") && nzchar(trimws(substring(heading, 3L))),
    "The README must begin with the approved project and dataset title")
  substring(heading, 3L)
}

public_overview <- function(title) c(
  title,
  "The data cover 39 entries in eight crop groups across Emmaloba and Essunza over three study seasons. They describe germination, field development, morphology, reproductive traits and post-harvest seed characteristics.",
  "The field observation unit is a seasonal bed. Each entry was assessed in three blocks per site and season. Organs and plants are subsamples within beds. Seed measurements in Seasons 2 and 3 are additionally nested within sampled pumpkin fruits.",
  "The germination observation unit is one batch per entry, site and season. Each batch supplied three field beds. Germination counts are cumulative and describe the period from sowing through the last germination day entered in the form.",
  "Open tlv_analysis_ready.xlsx and start on field_units for the field beds or germination for the batches. The guide below matches the workbook tabs. Data Dictionary explains the columns on each sheet. The JSON dictionary maps Excel sheet names to the companion R tables.",
  "Dates use YYYY-MM-DD. A blank Excel data cell is NA in R. A blank may indicate an inapplicable or unanswered question, or an undefined calculation. See field_question_status for the classification of questionnaire fields. Zero, None and Mixture can be recorded values.",
  "Choices lists permitted values or response labels in JSON notation. A blank Choices cell indicates that no finite list is specified. For multiple-selection questions and options that vary by crop or season, choice_availability provides the exact combinations.",
  "Germination and sample tabs use the corresponding XLSForm section names. field_units brings together Vegetative, Inflorescence, Fruit, Seed and Post Harvest responses for each bed. The summary tabs contain calculated statistics. Four Season 1 Cowpea germination submissions use an earlier form version whose exact definition could not be independently verified."
)
