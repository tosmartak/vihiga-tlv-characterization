# Build the catalogue from the scientific freeze. Run from the repository root.
# Rscript --vanilla scripts/04-analysis/catalogue.R

assert <- function(ok, message) {
  if (!isTRUE(ok)) stop(message, call. = FALSE)
}

load_project_library <- function() {
  r_version <- paste0("R-", R.version$major, ".", sub("\\..*$", "", R.version$minor))
  root <- "renv/library"
  candidates <- unique(c(Sys.getenv("TLV_R_LIBRARY"),
    file.path(root, r_version, R.version$platform),
    file.path(list.dirs(root, recursive = FALSE), r_version, R.version$platform)))
  candidates <- candidates[nzchar(candidates) & dir.exists(candidates)]
  assert(length(candidates) == 1L, "Restore the project R library or specify TLV_R_LIBRARY.")
  project_library <- normalizePath(candidates, winslash = "/")
  .libPaths(c(project_library, .libPaths()))
  lock <- jsonlite::read_json("renv.lock")
  for (package in c("jsonlite", "digest")) {
    assert(requireNamespace(package, quietly = TRUE) &&
             startsWith(normalizePath(find.package(package), winslash = "/"),
                      paste0(project_library, "/")) &&
             as.character(utils::packageVersion(package)) == lock$Packages[[package]]$Version,
           paste(package, "must match renv.lock in the project library."))
  }
}

check_hash <- function(path, expected) {
  size <- file.info(path)$size
  assert(!is.na(size), paste("Missing scientific freeze file:", path))
  bytes <- readBin(path, "raw", n = size)
  assert(length(bytes) == size &&
           identical(digest::digest(bytes, algo = "sha256", serialize = FALSE), expected),
         paste("Scientific freeze fingerprint differs or file is unavailable:", path))
}

check_freeze <- function(release, analysis_plan_path = "docs/analysis-plan.md") {
  assert(identical(release$status, "scientifically_frozen_private") &&
           identical(release$freeze$version, "1.0.0"), "Expected scientific freeze v1.0.0.")
  for (record in c(release$outputs, release$external_choices)) {
    check_hash(record$path, record$sha256)
  }
  for (record in release$source_versions) {
    check_hash(record$form, record$form_sha256)
  }
  check_hash(analysis_plan_path, release$analysis_plan_sha256)
  check_hash("docs/data-cleaning-decisions.md", release$rules_sha256)
}

esc <- function(x) {
  x <- gsub("&", "&amp;", as.character(x), fixed = TRUE)
  x <- gsub("<", "&lt;", x, fixed = TRUE)
  x <- gsub(">", "&gt;", x, fixed = TRUE)
  gsub('"', "&quot;", x, fixed = TRUE)
}

join <- function(x) paste(x, collapse = "")
reference_line_key <- function(label) paste0('<span class="reference-line-key">', esc(label), '</span>')
fmt <- function(x) formatC(x, format = "d", big.mark = ",")
public_crop <- function(x) sub("^African Nightshade$", "African nightshade", x)

report_table <- function(x, title, id = "", cells = matrix(esc(as.matrix(x)), nrow(x)), note = "",
                         headings = esc(names(x))) {
  heading <- paste0('<th scope="col">', headings, "</th>")
  rows <- vapply(seq_len(nrow(x)), function(i) {
    paste0('<tr><th scope="row">', cells[i, 1], "</th>",
           join(paste0("<td>", cells[i, -1], "</td>", recycle0 = TRUE)), "</tr>")
  }, "")
  attribute <- if (nzchar(id)) paste0(' id="', id, '"') else ""
  note <- if (nzchar(note)) paste0('<small class="caption-note">', esc(note), '</small>') else ""
  paste0('<div class="scroll"><table', attribute, '><caption>', title,
         note, "</caption><thead><tr>", join(heading), "</tr></thead><tbody>", join(rows),
         "</tbody></table></div>")
}

disclosure <- function(label, content, id = "") {
  paste0("<details", if (nzchar(id)) paste0(' id="', esc(id), '"') else "", "><summary>",
    esc(label), "</summary>", join(content), "</details>")
}

key <- function(...) paste(..., sep = "\034")

assemble_design <- function(d) {
  e <- d$entries[order(d$entries$species_group, d$entries$entry_name), ]
  b <- d$field_units
  g <- d$germination_batches
  a <- d$assessment_coverage
  stages <- c(vegetative = "Vegetative", inflorescence = "Inflorescence", fruit = "Fruit",
              seed = "Seed", post_harvest = "Post-harvest")
  sites <- c(Emmaloba = "Luanda", Essunza = "Emuhaya")
  expected_batches <- expand.grid(entry_id = e$entry_id, location = names(sites), season = 1:3)
  batch_grid <- with(expected_batches, key(entry_id, location, season))
  assert(nrow(e) == 39L && length(unique(e$species_group)) == 8L &&
           !anyDuplicated(e$entry_id), "Unexpected roster.")
  roster <- utils::read.csv("instruments/choice-lists/crop_variety.csv", colClasses = "character")
  assert(setequal(with(e, key(species_group, entry_name, entry_label)),
                  with(roster, key(choice_filter, name, label))), "Roster differs from form choices.")
  assert(!anyDuplicated(g$batch_id) && !anyDuplicated(b$bed_id) &&
           setequal(with(g, key(entry_id, location, season)), batch_grid) &&
           nrow(g) == length(batch_grid), "Incomplete or duplicate germination batches.")
  expected_beds <- unlist(lapply(1:3, function(block) key(batch_grid, block)))
  assert(setequal(with(b, key(key(entry_id, location, season), block)), expected_beds) &&
           nrow(b) == length(expected_beds), "Incomplete or duplicate randomized beds.")
  m <- match(b$batch_id, g$batch_id)
  assert(all(with(b, key(entry_id, location, season, environment_id)) ==
               with(g[m, ], key(entry_id, location, season, environment_id))),
         "Bed-to-batch linkage differs from the design.")
  ai <- match(a$bed_id, b$bed_id)
  assert(!anyNA(ai) && !anyDuplicated(with(a, key(bed_id, stage))) &&
           setequal(a$stage, names(stages)) && nrow(a) == nrow(b) * length(stages) &&
           all(a$expected == !(a$stage == "fruit" & b$species_group[ai] == "Amaranth")) &&
           all(a$present == a$expected), "Field coverage differs from the frozen design.")
  assert(all(g$complete_daily_grid) && all(!is.na(g$sowing_date)) &&
           all(tabulate(match(d$germination_days$batch_id, g$batch_id), nrow(g)) == g$n_recorded_days),
         "Daily germination coverage disagrees with the frozen batch counts.")
  list(entries = e, beds = b, batches = g, assessments = a, stages = stages, sites = sites)
}

site_calendar <- function(design) {
  g <- design$batches
  z <- expand.grid(Site = names(design$sites), Season = 1:3, stringsAsFactors = FALSE)
  z$Subcounty <- unname(design$sites[z$Site])
  dates_by_site_season <- vapply(seq_len(nrow(z)), function(i) {
    dates <- g$sowing_date[g$location == z$Site[i] & g$season == z$Season[i]]
    format(range(dates), "%d %b %Y")
  }, character(2))
  z[["Earliest recorded sowing date"]] <- dates_by_site_season[1, ]
  z[["Latest recorded sowing date"]] <- dates_by_site_season[2, ]
  z[, c("Season", "Site", "Subcounty", "Earliest recorded sowing date", "Latest recorded sowing date")]
}

design_figure <- function(design) {
  paste0('<figure id="design"><div class="design-flow">',
    '<div class="flow-start"><span>Study setting</span><strong>2 sites × 3 seasons</strong>',
    '<small>6 site-season environments</small></div>',
    '<div class="connector" aria-hidden="true">↓</div>',
    '<div class="flow-start"><span>Within each environment</span><strong>',
    nrow(design$entries), ' entries</strong><small>Every entry represented at both sites in every season</small></div>',
    '<div class="connector" aria-hidden="true">↓</div><div class="flow-pair">',
    '<div><span>Nursery</span><strong>1 batch per entry</strong><small>',
    nrow(design$batches), ' batches overall. Daily counts belong to their batch.</small></div>',
    '<div class="flow-link">Seedlings supplied <span aria-hidden="true">→</span></div>',
    '<div><span>Field</span><strong>3 beds per entry</strong><small>',
    nrow(design$beds), ' beds overall. Each bed is in a different block.</small></div></div></div>',
    '<figcaption><b>Figure 1 · Study design and observation units</b> ',
    'Each field block contains all 39 entries. Organ and plant observations are nested within a bed. ',
    'Individual seed measurements in Seasons 2 and 3 are nested within sampled pumpkin fruits. ',
    'The arrows show design relationships and seedling supply.</figcaption></figure>')
}

coverage_tables <- function(design) {
  e <- design$entries
  a <- design$assessments
  b <- design$beds
  g <- design$batches
  env <- site_calendar(design)
  x <- data.frame(Entry = e$entry_name, check.names = FALSE)
  for (j in seq_len(nrow(env))) {
    s <- env$Season[j]
    loc <- env$Site[j]
    x[[paste("Season", s, "·", loc)]] <- vapply(e$entry_id, function(entry) {
      ix <- b$entry_id == entry & b$location == loc & b$season == s
      stage <- a[a$bed_id %in% b$bed_id[ix], ]
      batch <- sum(g$entry_id == entry & g$location == loc & g$season == s)
      expected <- sum(stage$expected) + 1L
      observed <- sum(stage$present & stage$expected) + batch
      skipped <- sum(!stage$expected)
      paste0(observed, " of ", expected, if (skipped) " †")
    }, "")
  }
  panels <- lapply(unique(e$species_group), function(crop) {
    panel <- x[e$species_group == crop, , drop = FALSE]
    cells <- matrix(esc(as.matrix(panel)), nrow(panel))
    cells[, -1] <- paste0('<span class="coverage">', cells[, -1], '</span>')
    report_table(panel, paste(esc(public_crop(crop)), "· Assessments recorded out of those expected"),
      paste0("coverage-", match(crop, unique(e$species_group))), cells,
      note = paste("Each cell combines one nursery batch and the field assessments expected on three beds.",
        if (crop == "Amaranth") "† The amaranth questionnaire schedule covers four field stages per bed, excluding Fruit." else ""))
  })
  paste0('<div id="coverage"><h3>Table S1 · Assessment coverage for all 39 entries</h3><p class="note">',
    'Each cell shows how many assessments were recorded out of those expected for one entry at one site in one season.</p>',
    '<p class="mobile-note note">Scroll the tables horizontally to see all six environments.</p>',
    join(panels), "</div>")
}

stage_table <- function(design) {
  a <- design$assessments
  b <- design$beds
  g <- design$batches
  output <- data.frame(`Assessment stage` = c("Germination",
    unname(replace(design$stages, names(design$stages) == "fruit", "Fruit †"))), check.names = FALSE)
  for (s in 1:3) {
    x <- a[a$bed_id %in% b$bed_id[b$season == s], ]
    expected <- c(nrow(design$entries) * length(design$sites),
                  vapply(names(design$stages), function(stage) sum(x$stage == stage & x$expected), 0L))
    observed <- c(sum(g$season == s),
                  vapply(names(design$stages), function(stage) sum(x$stage == stage & x$present), 0L))
    output[[paste("Season", s)]] <- paste0(observed, " of ", expected)
  }
  report_table(output, "Assessments recorded out of those expected, by stage and season", "stage-coverage",
    note = "Germination is counted once per nursery batch. Field stages are counted once per bed where the questionnaire calls for that stage.")
}

question_labels <- function(roles, questions) {
  labels <- vapply(questions, function(q) {
    for (form in roles) if (!is.null(form[[q]])) return(trimws(form[[q]]$label))
    stop("No questionnaire role for ", q, call. = FALSE)
  }, "")
  labels <- sub("^Number of leafs/leaflets/leaf blade to be sampled$", "Declared number of leaves, leaflets or blades", labels)
  refinements <- c(
    date_first_flower = "First flowering date (first female flower for pumpkin)",
    fruiting_date = "Date when 50% of plants had pods, siliques or fruits",
    maturity_date = "Date when pods, siliques or fruits changed colour in over 50% of plants",
    seed_wt_1000 = "Mass of 1,000 seeds (g)",
    os_flesh_texture = "Other flesh texture description",
    fruit_lb_ratio = "Recorded fruit length-to-breadth ratio",
    no_plant_pod_frt_sample = "Declared number of plants for fruit or pod counts and vine traits",
    no_plant_sample = "Declared number of plants for height, breadth or branching")
  shared <- intersect(names(labels), names(refinements))
  labels[shared] <- refinements[shared]
  labels
}

parent_matrix <- function(d, roles, design) {
  q <- d$field_question_status
  b <- design$beds
  questions <- unique(q$question)
  labels <- question_labels(roles, questions)
  first_role <- lapply(questions, function(n) {
    for (form in roles) if (!is.null(form[[n]])) return(form[[n]])
  })
  source <- vapply(first_role, function(role) role$table, "")
  row <- vapply(first_role, function(role) role$excel_row, 1L)
  stage <- unname(design$stages[source])
  bi <- match(q$bed_id, b$bed_id)
  assert(!anyNA(bi) && !anyNA(stage) && !anyDuplicated(with(q, key(bed_id, question))) &&
           nrow(q) == nrow(b) * length(questions), "Incomplete field-question status grid.")
  statuses <- c(observed_valid = "Observed", asked_unanswered = "Unanswered",
    structural_not_applicable = "Inapplicable", stage_not_applicable = "Stage unasked",
    question_not_in_season_form = "Absent from form", source_calculated_field = "Source calculation",
    source_control_limitation = "Control limitation")
  assert(all(q$status %in% names(statuses)), "Unknown field-question status.")
  grid <- table(factor(q$question, levels = questions),
    factor(b$species_group[bi], levels = unique(design$entries$species_group)), b$season[bi],
    factor(q$status, levels = names(statuses)))
  tables <- lapply(dimnames(grid)[[2]], function(crop) {
    x <- data.frame(Question = unname(labels), `Form section` = stage, check.names = FALSE)
    for (s in 1:3) {
      x[[paste("Season", s)]] <- apply(grid[, crop, s, ], 1, function(count) {
        n <- count[count > 0]
        paste(paste(n, statuses[names(n)]), collapse = " · ")
      })
    }
    x <- x[order(match(source, names(design$stages)), row), ]
    disclosure(paste(public_crop(crop), "·", nrow(x), "field questions"),
               report_table(x, esc(paste(public_crop(crop), "field-question status by season")),
                            paste0("questions-", match(crop, dimnames(grid)[[2]]))))
  })
  list(html = join(tables), totals = setNames(as.integer(table(factor(q$status, levels = names(statuses)))), statuses))
}

repeat_inventory <- function(d, p, design) {
  counts <- p$repeat_counts
  m <- match(key(counts$season, counts$survey_id),
             key(p$field_source_map$season, p$field_source_map$survey_id))
  assert(!anyDuplicated(with(p$field_source_map, key(season, survey_id))) && !anyNA(m) &&
           all(counts$declared == counts$clean_rows) &&
           all(counts$raw_rows - counts$excluded == counts$clean_rows),
         "Declared and retained repeat counts do not reconcile.")
  counts$bed_id <- p$field_source_map$bed_id[m]
  b <- design$beds[match(counts$bed_id, design$beds$bed_id), ]
  assert(!anyNA(b$bed_id), "Unknown bed in the retained sample inventory.")
  counts$species_group <- b$species_group
  counts$location <- b$location
  repeats <- data.frame(
    source = c("leaf_details", "stalk_details", "fruit_slq_details", "pod_details", "peduncle_details",
      "plant_pod_frt_details", "plant_details", "pod_frt_slq_seed_details", "seeds_details"),
    table = c("leaf", "stalk", "fruit_slq", "pod", "peduncle", "plant_reproductive",
      "plant", "seed_bearing_unit", "seed"),
    label = c("Leaves, leaflets or blades", "Inflorescence stalks", "Fruit-section fruits or siliques",
      "Fruit-section pods", "Peduncles", "Plants for reproductive counts or vine traits",
      "Plants for height, breadth or branching", "Seed-section pods, fruits or siliques",
      "Individual seeds within pumpkin fruit"),
    stringsAsFactors = FALSE)
  traits <- list(
    leaf = c(leaf_sample_length = "leaf_length_cm", leaf_sample_width = "leaf_width_cm"),
    stalk = c(sample_stalk_length = "stalk_length_cm"),
    fruit_slq = c(fruit_slq_sample_length = "fruit_slq_length_cm",
      fruit_slq_sample_width = "fruit_slq_width_cm", fruit_sample_weight = "fruit_slq_mass_g"),
    pod = c(pod_sample_length = "pod_length_cm", pod_sample_width = "pod_width_cm"),
    peduncle = c(peduncle_sample_pods = "pods_per_peduncle"),
    plant_reproductive = c(plant_sample_pod_frts = "reproductive_units_per_plant",
      plant_sample_no_of_laterals = "laterals_per_plant", plant_sample_main_vine_length = "main_vine_length_cm"),
    plant = c(plant_sample_height = "plant_height_cm", plant_sample_width = "plant_breadth_cm",
      plant_sample_branching = "primary_branches_per_plant"),
    seed_bearing_unit = c(fruit_sample_length = "fruit_length_cm", fruit_sample_width = "fruit_width_cm",
      frt_sample_weight_g = "fruit_mass_g", pod_frt_slq_sample_seeds = "seeds_per_reproductive_unit"),
    seed = c(sample_seed_length_mm = "seed_length_cm", sample_seed_width_mm = "seed_width_cm"))
  labels <- list(
    leaf = c("Leaf, leaflet or blade length (cm)", "Leaf, leaflet or blade breadth (cm)"),
    stalk = "Inflorescence stalk length (cm)",
    fruit_slq = c("Fruit or silique length (cm)", "Fruit or silique breadth (cm)", "Fruit mass at maturity (g)"),
    pod = c("Pod length (cm)", "Pod breadth (cm)"),
    peduncle = "Pods per peduncle (count)",
    plant_reproductive = c("Fruits or pods per plant (count)", "Laterals per plant (count)", "Main vine length (cm)"),
    plant = c("Plant height (cm)", "Plant breadth (cm)", "Primary branches per plant (count)"),
    seed_bearing_unit = c("Pumpkin fruit length (cm)", "Pumpkin fruit breadth (cm)", "Pumpkin fruit mass (g)",
      "Seeds per pod, silique or fruit (count)"),
    seed = c("Individual seed length (cm)", "Individual seed breadth (cm)"))
  stages <- c("Vegetative", "Inflorescence", rep("Fruit", 4), rep("Seed", 3))
  measure_rows <- list()
  depth_rows <- list()
  for (i in seq_len(nrow(repeats))) {
    block <- repeats$table[i]
    source <- repeats$source[i]
    cts <- counts[counts$source_table == source, ]
    samples <- d[[paste0(block, "_samples")]]
    is_seed <- block == "seed"
    for (s in 1:3) {
      form <- p$full_question_roles[[s]]
      declared <- cts[cts$season == s, ]
      x <- samples[samples$season == s, ]
      # Seed repeat rows are nested inside fruits. Check counts at bed level here
      # and at fruit level against the clean fruit summaries below.
      total_by_bed <- function(bed, n) {
        if (!length(bed)) return(integer())
        sums <- tapply(n, bed, sum)
        sums[order(names(sums))]
      }
      assert(identical(total_by_bed(declared$bed_id, declared$clean_rows),
                       total_by_bed(x$bed_id, rep(1L, nrow(x)))), paste("Repeat counts disagree:", block, s))
      for (crop in unique(declared$species_group)) {
        a <- declared[declared$species_group == crop, ]
        z <- x[x$species_group == crop, ]
        for (j in seq_along(traits[[block]])) {
          q <- names(traits[[block]])[j]
          role <- form[[q]]
          valid <- sum(!is.na(z[[traits[[block]][j]]]))
          if (is.null(role)) {
            assert(valid == 0L, paste("Observed measurement absent from form:", q, s))
            next
          }
          assert(role$table == source, paste("Unexpected form role:", q, s))
          rule <- role$relevant
          # These repeat measurements have either no additional gate or a crop
          # list. Parent repeat eligibility is already established by its counts.
          terms <- strsplit(rule, " or ", fixed = TRUE)[[1]]
          terms <- trimws(terms)
          pattern <- "^\\$\\{crop_species\\} = '([^']+)'$"
          assert(!nzchar(rule) || all(grepl(pattern, terms)), paste("Unrecognized measurement gate:", q, s))
          applicable <- !nzchar(rule) || crop %in% sub(pattern, "\\1", terms)
          assert(valid <= sum(a$declared) && (applicable || valid == 0L), paste("Value outside repeat gate:", q))
          measure_rows[[length(measure_rows) + 1L]] <- data.frame(
            Crop = public_crop(crop), Season = s, Section = stages[i],
            Measurement = labels[[block]][j], Beds = length(unique(a$bed_id)),
            Coverage = if (applicable) paste(fmt(valid), "of", fmt(sum(a$declared))) else "Inapplicable")
        }
        for (site in names(design$sites)) {
          z <- a[a$location == site, ]
          freq <- table(z$clean_rows)
          depth_rows[[length(depth_rows) + 1L]] <- data.frame(
            Crop = public_crop(crop), Season = s, Site = site, Block = repeats$label[i],
            Beds = length(unique(z$bed_id)), Parents = nrow(z), Samples = sum(z$clean_rows),
            Depth = paste(paste0(names(freq), " (", as.integer(freq), ")"), collapse = " · "))
        }
      }
    }
  }
  # Season 1 seed dimensions were individual fields on the parent fruit row.
  # Later seed dimensions are individual measurements within that parent.
  f <- d$seed_fruit_summary
  nested <- f$season > 1L
  actual_seed_count <- table(d$seed_samples$parent_fruit_id)
  assert(!anyDuplicated(f$parent_fruit_id) && setequal(names(actual_seed_count), f$parent_fruit_id[nested]) &&
           all(f$seed_length_cm_n_valid[nested] == actual_seed_count[f$parent_fruit_id[nested]]) &&
           all(f$seed_width_cm_n_valid[nested] == actual_seed_count[f$parent_fruit_id[nested]]) &&
           all(!is.na(f$seed_length_cm_mean[!nested])) && all(!is.na(f$seed_width_cm_mean[!nested])),
         "Seed values do not reconcile at the sampled-fruit level.")
  for (label in c("Seed length (cm), direct value per fruit", "Seed breadth (cm), direct value per fruit")) {
    measure_rows[[length(measure_rows) + 1L]] <- data.frame(
      Crop = "Pumpkin", Season = 1, Section = "Seed", Measurement = label,
      Beds = length(unique(f$bed_id[!nested])), Coverage = paste(sum(!nested), "of", sum(!nested)))
  }
  overview <- data.frame(`Sampling block` = repeats$label, check.names = FALSE)
  for (s in 1:3) {
    overview[[paste("Season", s)]] <- vapply(repeats$source, function(source) {
      x <- counts[counts$source_table == source & counts$season == s, ]
      if (!nrow(x)) return("No repeat")
      paste0(fmt(sum(x$clean_rows)), " samples · ", fmt(length(unique(x$bed_id))), " beds")
    }, "")
  }
  counts$block_label <- repeats$label[match(counts$source_table, repeats$source)]
  list(coverage = do.call(rbind, measure_rows), depth = do.call(rbind, depth_rows), counts = counts,
       overview = overview)
}

depth_table <- function(counts) {
  groups <- split(counts, with(counts, key(species_group, source_table, season)))
  vary <- Filter(function(x) length(unique(x$clean_rows)) > 1L, groups)
  assert(length(vary) == 4L && all(vapply(vary, function(x) all(x$clean_rows %in% 1:10), TRUE)),
         "Unexpected variable-depth groups.")
  x <- do.call(rbind, lapply(vary, function(z) {
    freq <- tabulate(z$clean_rows, nbins = 10L)
    data.frame(
      `Crop and season` = paste(public_crop(z$species_group[1]), "· Season", z$season[1]),
      `Sampling block` = z$block_label[1], Beds = nrow(z), t(freq), check.names = FALSE)
  }))
  names(x)[-(1:3)] <- as.character(1:10)
  cells <- matrix(esc(as.matrix(x)), nrow(x))
  for (i in seq_len(nrow(x))) {
    for (j in 4:ncol(x)) {
      n <- x[[j]][i]
      cells[i, j] <- if (n) paste0('<span class="depth-count" style="--shade:',
        sprintf("%.3f", 0.12 + 0.7 * n / x$Beds[i]), '">', n, '</span>') else '<span class="depth-zero">0</span>'
    }
  }
  paste0('<div id="depth-distribution"><h4>Table S2 · Where sample depth varied across beds</h4><p class="note">',
    'Each tile gives the number of beds with the indicated number of retained samples. Darker tiles indicate a larger share of beds within that row. ',
    'All declared samples were retained in these four combinations.</p>',
    report_table(x, "Number of beds at each sample depth (1 to 10 samples per bed)", "depth-grid", cells),
    '</div>')
}

choice_changes <- function(d, roles) {
  x <- d$choice_availability
  id <- with(x, key(species_group, question, option))
  a <- x[x$season == 1L, ]
  b <- x[x$season == 2L, ]
  c <- x[x$season == 3L, ]
  ids <- lapply(1:3, function(s) id[x$season == s])
  assert(!anyDuplicated(key(x$season, id)) && setequal(ids[[1]], ids[[2]]) &&
           setequal(ids[[2]], ids[[3]]), "Choice availability has inconsistent keys.")
  b <- b[match(ids[[1]], ids[[2]]), ]
  c <- c[match(ids[[1]], ids[[3]]), ]
  assert(all(b$offered == c$offered), "Season 2 and 3 choices differ.")
  changed <- a$offered != b$offered
  assert(sum(changed) == 8L && all(b$offered[changed]), "Unexpected option availability changes.")
  z <- a[changed, ]
  data.frame(Crop = public_crop(z$species_group),
             Descriptor = unname(question_labels(roles, z$question)),
             `Option added after Season 1` = z$option, check.names = FALSE)
}

catalogue_style <- '
:root{--ink:#162d26;--soft:#465b52;--green:#1d5946;--line:#d7e4dc;--paper:#fcfbf7;--mint:#e7f3eb;--rust:#89511e}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.58 system-ui,sans-serif}
main{max-width:1136px;margin:0 auto;padding:0 48px 68px}
header{padding:44px 0 32px;border-top:9px solid var(--green);border-bottom:1px solid var(--line)}
.eyebrow,.tag{display:block;color:var(--green);font-size:.77rem;font-weight:800;letter-spacing:.11em;text-transform:uppercase}
h1,h2,h3{font-family:Georgia,serif;line-height:1.15;text-wrap:balance}
h1{max-width:870px;font-size:clamp(2.35rem,5vw,4.25rem);margin:.28em 0 .24em;font-weight:500}
.subtitle{font:clamp(1.12rem,2.3vw,1.7rem)/1.3 Georgia,serif;color:var(--soft);max-width:700px}
nav{display:flex;gap:10px 24px;flex-wrap:wrap;margin-top:21px}
a{color:var(--green);text-underline-offset:3px}
section{padding-top:40px}
h2{font-size:clamp(1.9rem,3.5vw,2.7rem);margin:8px 0 14px}
h3{font-size:1.46rem;margin:30px 0 9px}
p{max-width:81ch;margin:0 0 14px}
.lede{font-size:1.12rem;max-width:76ch}
.design-flow{background:var(--mint);border-radius:12px;padding:22px;display:grid;justify-items:center}
.design-flow span,.design-flow small,.design-flow strong{display:block}
.design-flow strong{font-size:1.22rem}
.flow-start,.flow-pair>div:not(.flow-link){background:#fff;border:1px solid #bcd6c8;border-radius:9px;padding:11px 19px;text-align:center}
.flow-start{width:min(100%,440px)}
.flow-start>span,.flow-pair>div>span:first-child{font-size:.8rem;color:var(--green);font-weight:700}
.connector{font-size:1.27rem;color:var(--green);line-height:1.4}
.flow-pair{display:grid;grid-template-columns:1fr 130px 1fr;align-items:stretch;width:min(100%,760px)}
.flow-link{align-self:center;text-align:center;color:var(--green);font-size:.8rem;font-weight:700}
.flow-link span{font-size:1.45rem;line-height:1}
figure{margin:21px 0 25px}
figcaption,.note{font-size:.9rem;color:var(--soft);margin:8px 0 12px}
figcaption b{color:var(--ink)}
.scroll{overflow-x:auto;margin:12px 0 18px}
#entries th:nth-child(2),#entries td:nth-child(2){text-align:center;width:17%}
#entries th:first-child{width:16%}
.entry-list{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:16px;row-gap:3px}
.entry-list small{display:block;color:var(--soft);font-weight:400}
table{width:100%;border-collapse:collapse;background:#fff;font-size:.91rem;line-height:1.38}
caption{text-align:left;font-weight:750;color:var(--ink);padding:0 0 7px}
.caption-note{display:block;font-weight:400;color:var(--soft);margin-top:4px}
th,td{text-align:left;vertical-align:top;border-bottom:1px solid var(--line);padding:7px 10px}
thead th{background:#edf4ef;color:#183c30}
tbody th{font-weight:600}
tbody tr:nth-child(even){background:#f8faf8}
details{border:1px solid var(--line);border-radius:8px;background:#fff;margin:8px 0;padding:0 12px}
summary{cursor:pointer;font-weight:700;color:var(--green);padding:8px 0}
#coverage table{table-layout:fixed;min-width:705px}
#coverage thead th:first-child{width:30%}
#coverage th:not(:first-child),#coverage td{text-align:center}
#coverage tbody th{overflow-wrap:break-word}
.coverage{display:block;border-radius:4px;background:#dceee3;color:#214d39;font-weight:750;padding:3px 0;font-variant-numeric:tabular-nums}
#coverage td{padding:4px}
#depth-grid{min-width:685px}
#depth-grid td:nth-child(n+3),#depth-grid th:nth-child(n+3){text-align:center}
#depth-grid td:nth-child(n+4){width:4.8%;padding:5px 3px}
.depth-count,.depth-zero{display:block;border-radius:4px;padding:3px;font-variant-numeric:tabular-nums}
.depth-count{background:rgba(65,158,115,var(--shade));color:#142f26;font-weight:800}
.depth-zero{color:#52675c}
.mobile-note{display:none}
.print-note{display:none}
.rule-note{padding:13px 17px;background:#fff6e9;border-left:4px solid var(--rust);margin:12px 0 18px}
.rule-note p:last-child{margin-bottom:0}
.nursery-plots{display:grid;grid-template-columns:18px repeat(3,minmax(0,1fr));gap:10px;margin:12px 0}
.nursery-y-label,.nursery-y-mobile{writing-mode:vertical-rl;transform:rotate(180deg);white-space:nowrap;font-size:.78rem;font-weight:700;color:var(--ink)}
.nursery-y-label{justify-self:center;align-self:center}
.nursery-y-mobile{display:none}
.nursery-panel{position:relative;margin:0;padding:9px;background:#fff;border:1px solid var(--line);border-radius:8px;align-self:center}
.nursery-panel figcaption{margin:0;text-align:center;font-weight:750;color:var(--ink)}
.nursery-panel svg{display:block;width:100%;height:auto}
.nursery-panel text{font:11px system-ui,sans-serif;fill:#40574d}
.nursery-panel .gridline{stroke:#dbe6df;stroke-width:1}
.nursery-panel .trace{fill:none;stroke-width:2.25;stroke-linejoin:round}
.nursery-panel .emmaloba{stroke:#13614d}
.nursery-panel .essunza{stroke:#864a26}
.nursery-panel .trace.essunza{stroke-dasharray:5 3}
.nursery-panel .finish.emmaloba{fill:#13614d}
.nursery-panel .finish.essunza{fill:#fff;stroke-width:1.7}
.nursery-legend{display:flex;gap:8px 20px;flex-wrap:wrap;font-size:.9rem;color:var(--soft)}
.nursery-legend b:first-child{color:#13614d}
.nursery-legend b:last-child{color:#864a26}
.nursery-tiles{min-width:770px;table-layout:fixed}
.nursery-tiles thead th:first-child{width:27%}
.nursery-tiles th:not(:first-child),.nursery-tiles td{text-align:center}
.nursery-tiles td{padding:4px}
.nursery-tile{display:block;padding:4px 2px;border-radius:4px;background:rgba(78,153,116,var(--shade))}
.nursery-tile small{display:block;white-space:nowrap}
.batch-share{display:block;padding:3px 6px;border-radius:4px;background:rgba(78,153,116,var(--shade));font-weight:750}
.batch-share small{display:block;font-weight:400}
.site-value{display:block;padding:4px 6px;text-align:center;font-weight:750;border-radius:4px}
.site-value.emmaloba{background:rgba(78,153,116,var(--shade))}
.site-value.essunza{background:rgba(192,128,70,var(--shade))}
.site-value.tie{background:#edf1ee}
.nursery-support{min-width:675px}
.nursery-records h5{font-size:1rem;margin:16px 0 4px}
.nursery-records details{margin-bottom:12px}
.nursery-highlight{padding:12px 16px 4px;border:1px solid #bcd6c8;background:#f3f8f4;border-radius:10px}
.nursery-highlight h4{margin:0 0 7px}
.descriptor-plot{overflow-x:auto;background:#fff;border:1px solid var(--line);border-radius:8px}
.descriptor-plot svg{display:block;width:100%;height:auto;min-width:850px}
.descriptor-plot text{font:14px system-ui,sans-serif;fill:var(--ink)}
.descriptor-plot .axis{font-size:13px;fill:var(--soft)}
.descriptor-plot .panel-label{font-weight:750}
.descriptor-plot .token{font-size:12px;font-weight:750;fill:#fff}
.descriptor-plot .gridline{stroke:var(--line);stroke-width:1}
.descriptor-legend{display:flex;flex-wrap:wrap;gap:6px 20px;margin:9px 0;font-size:.88rem}
.descriptor-legend span{display:inline-flex;align-items:baseline;gap:6px}
.descriptor-legend b{display:inline-block;min-width:1.4rem;padding:0 3px;color:#fff;text-align:center;border-radius:3px}
.descriptor-legend .colour-chip{border:1px solid #43574d;color:#fff;text-shadow:0 0 2px #132721,0 0 2px #132721,0 1px 2px #132721}
.descriptor-plot .colour-token{paint-order:stroke;stroke:#182c24;stroke-width:1.5px}
.plant-type-key{display:grid;grid-template-columns:repeat(2,minmax(0,130px));gap:8px}
.plant-type-key .plant-type-class{display:grid;justify-items:center;gap:3px;padding:6px 8px 8px;background:#fff;border:1px solid var(--line);border-radius:7px}
.plant-type-class svg{display:block;width:70px;height:48px;max-width:100%;color:#245b49}
.plant-type-class .plant-type-label{display:flex;align-items:center;gap:7px;font-weight:700}
.agreement-key b{height:.9rem;align-self:center}
.agreement-key .within-only{background:repeating-linear-gradient(135deg,#68518d 0 4px,#8a78a8 4px 6px)}
.agreement-key .within-different{background:radial-gradient(circle,#cf9b75 1px,#a36130 1px);background-size:5px 5px}
.descriptor-frequencies{min-width:890px}
.descriptor-frequencies th:first-child{width:23%}
.descriptor-frequencies th:nth-child(2){width:17%}
.descriptor-frequencies th:nth-child(n+3),.descriptor-frequencies td:nth-child(n+3){text-align:center}
.descriptor-frequencies thead th:nth-child(n+3){padding:6px 5px;font-size:.95em;white-space:nowrap}
.descriptor-frequency{display:block;white-space:nowrap;padding:2px;border-radius:3px;background:rgba(78,153,116,var(--shade))}
.descriptor-frequency small{display:block}
.leaf-panels{display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:10px}
.leaf-paired{grid-template-columns:repeat(auto-fit,minmax(min(100%,205px),340px))}
.leaf-panel{min-width:0;max-width:340px;margin:0;border:1px solid var(--line);border-radius:8px;background:#fff;padding:7px}
.leaf-panel h4{font:700 .88rem/1.25 system-ui,sans-serif;margin:0 0 4px;min-height:2.2em}
.leaf-panel svg{display:block;width:100%;height:auto}
.leaf-panel svg text,.leaf-partition svg text{font:11px system-ui,sans-serif;fill:#334d43}
.leaf-panel .gridline,.leaf-partition .gridline{stroke:#d5e2da;stroke-width:1}
.leaf-key{display:flex;flex-wrap:wrap;gap:3px 15px;margin:7px 0 11px;color:var(--soft);font-size:.86rem}
.leaf-key b{font-weight:800}
.leaf-measurement{display:flex;align-items:center;gap:14px;border-left:3px solid #87aa98;padding:8px 13px;margin:15px 0;background:#eff6f0}
.leaf-measurement svg{flex:0 0 96px;width:96px;height:80px}
.leaf-measurement p{margin:0}
.leaf-partition{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.leaf-partition svg{width:100%;height:auto;background:white;border:1px solid var(--line);border-radius:6px}
.leaf-data-table{min-width:720px}
.timing-plot{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:white}
.timing-plot svg{display:block;width:100%;height:auto;min-width:760px}
.timing-plot text{font:13px system-ui,sans-serif;fill:var(--ink)}
.timing-plot .axis{font-size:12px;fill:var(--soft)}
.timing-plot .gridline{stroke:#d8e4dd;stroke-width:1}
.timing-plot .rowline{stroke:#edf2ee;stroke-width:1}
.timing-table{min-width:720px}
.timing-value{display:block;font-variant-numeric:tabular-nums}
.timing-value small{display:block;color:var(--soft)}
.timing-legend{display:flex;flex-wrap:wrap;gap:4px 14px;margin:9px 0;font-size:.86rem}
.timing-legend b{display:inline-block;min-width:13px}
.arch-panels{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.arch-three{grid-template-columns:repeat(3,minmax(0,1fr))}
.arch-panel{min-width:0;border:1px solid var(--line);border-radius:8px;background:#fff;padding:6px 9px}
.arch-panel h4{margin:3px 0 0 5px;color:var(--green);font-size:.9rem}
.arch-panel svg{display:block;width:100%;height:auto}
.arch-axis{font:13px system-ui,sans-serif;fill:var(--ink)}
.arch-site{font-weight:750;fill:var(--green)}
.arch-grid{stroke:#e0eae4;stroke-width:1}
.arch-zero{stroke:#586f64;stroke-width:1.4;stroke-dasharray:4 3}
.reference-line-key::before{content:"";display:inline-block;width:1.6em;margin-right:.45em;vertical-align:middle;border-top:2px dashed #586f64}
.arch-median{stroke:#142d25;stroke-width:2.4;stroke-linecap:round}
.arch-single{max-width:510px}
.consistency-entry{color:#237060}
.consistency-entry:hover .consistency-trajectory{stroke-width:3;stroke-opacity:1}
.consistency-dot{fill:currentColor;stroke:#fff;stroke-width:.55}
.consistency-trajectory{fill:none;stroke:currentColor;stroke-width:1.55;stroke-opacity:.88}
.consistency-bed-range{stroke:currentColor;stroke-width:1.1;stroke-opacity:.43}
.consistency-key{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px 8px;margin:3px 5px 7px;padding:0;list-style:none;font-size:.76rem;line-height:1.2}
.consistency-key li{display:flex;align-items:baseline;gap:5px;overflow-wrap:anywhere}
.consistency-key svg{width:24px;flex:none}
.consistency-grid-row{margin-bottom:10px;align-items:start}
.flowering-range-row{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);align-items:center;gap:5px;padding:4px 0;border-top:1px solid var(--line);font-size:.83rem}
.flowering-range-axis{border:0;color:var(--soft);font-size:.72rem}
.flowering-range-axis span:first-child{font-weight:700}
.flowering-range-row svg{width:100%;height:20px}
.flowering-range-axis svg{height:26px}
.consistency-shifts td:nth-child(n+2){text-align:right;font-variant-numeric:tabular-nums}
.entry-tools{display:flex;align-items:end;flex-wrap:wrap;gap:8px 16px;margin:14px 0}
.entry-tools[hidden]{display:none}
.entry-tools label{display:grid;gap:4px;font-size:.86rem;font-weight:700}
.entry-tools input,.entry-tools select{font:inherit;padding:7px 9px;border:1px solid #839a8e;border-radius:5px;background:white;color:var(--ink);max-width:100%}
.entry-tools input{width:min(320px,72vw)}
.entry-index table{min-width:650px}
.entry-crop-links,.entry-links{display:flex;flex-wrap:wrap;gap:5px 15px;font-size:.87rem}
.entry-crop{margin-top:34px}
.entry-card{background:white;border:1px solid var(--line);border-radius:8px;margin:18px 0;padding:16px;scroll-margin-top:12px;overflow-wrap:anywhere}
.entry-card h4{margin:2px 0 6px;font:700 1.32rem Georgia,serif}
.entry-card h5{margin:0 0 5px;font-size:.95rem;color:var(--green)}
.entry-meta{display:flex;gap:4px 17px;flex-wrap:wrap;font-size:.8rem;color:var(--soft);margin-bottom:7px}
.entry-meta code{font-size:.76rem}
.entry-settings{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin:8px 0}
.entry-setting{border:1px solid var(--line);border-radius:5px;padding:6px 8px;font-size:.83rem;line-height:1.35}
.entry-setting{grid-column:var(--season);grid-row:var(--site)}
.entry-setting strong{display:block}
.entry-setting small{display:block;color:var(--soft)}
.entry-bar{height:5px;margin:5px 0;background:#e6eee9;border-radius:5px;overflow:hidden}
.entry-bar span{display:block;background:#26735e;height:100%}
.entry-two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}
.entry-card .scroll{margin:6px 0 11px}
.entry-card table{font-size:.82rem;line-height:1.27}
.entry-card :is(th,td){padding:4px 6px}
.entry-card .note,.entry-card figcaption{font-size:.81rem;margin:5px 0 7px}
.entry-card :is(th,td) small{display:block;color:var(--soft)}
.entry-calendar table{min-width:510px}
.entry-measurements th:last-child,.entry-measurements td:last-child,.entry-identity th:nth-child(2){white-space:nowrap}
.entry-counts span{display:inline-block;margin-right:9px}
.entry-counts span b{font-variant-numeric:tabular-nums}
.entry-counts i{display:inline-block;width:.8em;height:.8em;border:1px solid #75887e;border-radius:3px;margin-right:4px;vertical-align:baseline}
.entry-card details{margin:8px 0}
.entry-card .entry-links{margin:8px 0 0}
.entry-evidence{padding:7px 9px;background:#eef6f0;border-left:3px solid var(--green);font-size:.86rem;margin:8px 0}
.entry-evidence p{margin:0 0 4px}
.entry-evidence p:last-child{margin:0}
.use-leads{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:14px 0}
.use-leads article,.use-study-card{background:white;border:1px solid var(--line);border-radius:7px;padding:11px 13px}
.use-leads h4,.use-study-card h4{margin:0 0 4px;color:var(--green);font-size:.94rem}
.use-leads p,.use-study-card p{margin:4px 0;font-size:.89rem}
.use-study-cards{display:none}
.use-matrix table{table-layout:fixed;font-size:.87rem}
.use-matrix th:first-child{width:18%}
.use-matrix td a{white-space:normal}
.use-cautions li{margin-bottom:8px}
.use-methods table th:first-child{width:22%}
.use-methods .scroll{margin-bottom:8px}
@media screen and (max-width:700px){
 .use-leads{grid-template-columns:1fr}
 .use-matrix{display:none}
 .use-study-cards{display:grid;gap:8px}
 .use-study-card b{display:block;margin-top:8px;color:var(--green);font-size:.84rem}}
@media(max-width:660px){.entry-two{grid-template-columns:1fr}.entry-settings{grid-template-columns:repeat(2,minmax(0,1fr))}
 .entry-setting{grid-column:auto;grid-row:auto}.entry-card{padding:11px}.entry-tools{align-items:start}}
@media screen and (max-width:630px){
 :is(.entry-calendar,.entry-index) caption{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
 .entry-identity table{table-layout:fixed}
 .entry-identity th:first-child{width:34%}
 .entry-identity th:nth-child(2){width:21%}
 .entry-calendar :is(th,td):first-child{position:sticky;left:0;background:#edf4ef;border-right:1px solid var(--line)}}
#consistency-distinguishing{table-layout:fixed;overflow-wrap:anywhere}
#consistency-distinguishing small{display:block;color:var(--soft)}
#consistency-distinguishing thead th:last-child{width:41%}
.consistency-value small{display:block;color:var(--soft)}
.consistency-empty{color:var(--soft)}
#consistency-profiles ~ details table{min-width:880px}
#consistency-descriptors details table{min-width:650px}
@media(max-width:540px){#observed-consistency .arch-axis{font-size:15px}
 #consistency-distinguishing :is(th,td){padding-inline:5px}}
.seed-hierarchy{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr) auto minmax(0,1.5fr);align-items:center;gap:9px}
.seed-hierarchy .arch-panel{padding:12px 14px}
.seed-hierarchy small{display:block;color:var(--soft)}
.seed-hierarchy .seed-step{color:var(--green);font-weight:750}
@media(max-width:720px){.arch-panels,.arch-three{grid-template-columns:1fr}.arch-panel{max-width:480px}}
@media screen and (max-width:720px){.seed-hierarchy{grid-template-columns:1fr}.seed-hierarchy .seed-step{justify-self:center;transform:rotate(90deg)}}
@media(max-width:630px){.leaf-partition{grid-template-columns:1fr}.leaf-partition svg{max-width:390px}.leaf-panel{max-width:none}}
footer{border-top:1px solid var(--line);margin-top:38px;padding-top:14px;color:var(--soft);font-size:.9rem}
@media(max-width:630px){main{padding:0 18px 38px}header{padding-top:28px}.entry-list{grid-template-columns:1fr}#entries th,#entries td{padding:6px}#entries th:nth-child(2),#entries td:nth-child(2){width:auto}.flow-pair{grid-template-columns:1fr}.flow-link{padding:6px 0}.flow-link span{transform:rotate(90deg)}.mobile-note{display:block}#coverage th:first-child{position:sticky;left:0;background:#edf4ef;border-right:1px solid var(--line)}}
@media(max-width:630px){.nursery-plots{grid-template-columns:1fr}.nursery-panel{max-width:365px;width:100%;min-height:175px;justify-self:center;padding-left:26px;display:flex;flex-direction:column;justify-content:center}.nursery-y-label{display:none}.nursery-y-mobile{display:block;position:absolute;left:7px;top:50%;transform:translateY(-50%) rotate(180deg);font-size:.69rem}}
@media print{body{background:#fff;font-size:10pt}main{max-width:none;padding:0}header{padding-top:15px}h1{font-size:29pt}section{padding-top:20px}table{font-size:8pt}th,td{padding:4px 6px}.scroll{overflow:visible}#coverage table,#depth-grid{min-width:0}h2,h3,caption,figcaption{break-after:avoid}tr{break-inside:avoid}details{break-inside:auto}thead{display:table-header-group}*{print-color-adjust:exact}}
@media print{#evidence{break-before:page}#design,#depth-distribution,#collection .scroll:has(#entries){break-inside:avoid}}
@media print{#design .design-flow{padding:11px}#design .flow-start,#design .flow-pair>div:not(.flow-link){padding-top:4px;padding-bottom:4px}
 #entries th,#entries td{padding-top:3px;padding-bottom:3px}nav{gap:4px 12px;font-size:9pt}}
@media print{.rule-note{break-inside:avoid}}
@media print{#nursery,#nursery-site-comparison{break-before:page}.nursery-plots{break-inside:avoid;grid-template-columns:18px repeat(3,minmax(0,1fr))}.nursery-y-label{font-size:.64rem}.nursery-support,.nursery-tiles{min-width:0}}
@media print{#vegetative{break-before:page}#vegetative h3{margin-top:22px}#vegetative p{margin-bottom:11px}.descriptor-figure{break-inside:avoid}.descriptor-plot{overflow:visible}.descriptor-plot svg,.descriptor-frequencies{min-width:0}}
@media print{#nursery-site-comparison~details:not([open]),#vegetative details:not([open]),.screen-note,footer{display:none}.print-note{display:block}}
@media print{#leaf-geometry{break-before:page}#leaf-geometry details:not([open]){display:none}
 #leaf-geometry h3{margin-top:22px}#leaf-partition-table th,#leaf-partition-table td{padding:2.5px 6px}
 .leaf-panels{grid-template-columns:repeat(2,minmax(0,1fr))}.leaf-panel{break-inside:avoid}.leaf-data-table{min-width:0}
 .leaf-partition,.leaf-figure,.leaf-partition-values{break-inside:avoid}}
@media print{#developmental-timing{break-before:page}#developmental-timing details:not([open]){display:none}
 #flowering-descriptors{break-before:page}.timing-figure{break-inside:avoid}.timing-plot{overflow:visible}
 .timing-plot svg,.timing-table{min-width:0}}
@media print{#plant-architecture{break-before:page;padding-top:8px}
 #plant-architecture .lede{font-size:11pt}#plant-architecture h3{margin-top:15px}
 #plant-architecture figure{margin:10px 0 12px}
 #plant-architecture details:not([open]){display:none}#plant-architecture figure,.arch-topic{break-inside:avoid}
 #plant-architecture .arch-panels{grid-template-columns:repeat(2,minmax(0,1fr))}
 #architecture-height .arch-panels{grid-template-columns:repeat(3,minmax(0,1fr))}
 #plant-architecture .arch-three{grid-template-columns:repeat(3,minmax(0,1fr))}
 #architecture-height .arch-panel svg{height:122px}#architecture-height .arch-axis{font-size:15px}
 #architecture-branches .arch-panel svg{height:154px}
 #architecture-pumpkin .arch-panel svg{height:245px}.arch-single{max-width:385px}}
@media print{#reproductive-phenotype{break-before:page}
 #reproductive-phenotype h3{margin-top:15px}#reproductive-phenotype figure{margin:10px 0 12px}
 #reproductive-phenotype details:not([open]){display:none}
 #reproductive-phenotype .arch-panels{grid-template-columns:repeat(2,minmax(0,1fr))}
 #reproductive-phenotype .arch-three{grid-template-columns:repeat(3,minmax(0,1fr))}
 #reproductive-geometry .arch-panel svg{height:120px}
 #reproductive-measurement-coverage th,#reproductive-measurement-coverage td{padding-top:3px;padding-bottom:3px}
 #reproductive-phenotype figure,.repro-topic{break-inside:avoid}}
@media print{#fruit-to-seed{break-before:page}
 #fruit-to-seed h3{margin-top:15px}#fruit-to-seed figure{margin:10px 0 12px;break-inside:avoid}
 #fruit-to-seed details:not([open]){display:none}
 #fruit-to-seed .arch-panels{grid-template-columns:repeat(3,minmax(0,1fr))}
 #seed-mass-figure .arch-panel svg{height:122px}}
@media print{#observed-consistency{break-before:page}
 #observed-consistency details:not([open]){display:none}
 #observed-consistency figure{break-inside:auto;margin:10px 0 12px}
 #observed-consistency .consistency-grid-row{break-inside:avoid}
 #consistency-flowering .arch-panel>svg{height:139px}
 #observed-consistency .consistency-key{font-size:7pt}
 #observed-consistency .flowering-range-row{font-size:8pt}
 #observed-consistency .arch-axis{font-size:14px}
 #observed-consistency .arch-panels{grid-template-columns:repeat(2,minmax(0,1fr))}
 #consistency-flowering{break-before:page}
 #consistency-descriptors{break-before:page}
 #observed-consistency h3{margin-top:18px}
 #observed-consistency p{margin-bottom:10px}
 #observed-consistency details table{min-width:0;table-layout:fixed;overflow-wrap:anywhere}
 #observed-consistency details :is(th,td){padding-inline:4px}
 #consistency-profiles ~ details details thead th:nth-child(-n+2){width:15%}}
@media print{#entry-catalogue{break-before:page}
 .entry-tools,.entry-crop-links,.entry-card details:not([open]){display:none}
 .entry-index table,.entry-calendar table{min-width:0;table-layout:fixed}
 .entry-card{margin:6px 0;padding:9px;line-height:1.22;break-inside:avoid}
 .entry-card h4{margin:1px 0 4px}
 .entry-card h5{margin:0 0 3px}
 .entry-card p{max-width:none}
 .entry-meta{margin-bottom:4px}
 .entry-setting{padding:4px 6px;line-height:1.2}
 .entry-bar{margin:3px 0}
 .entry-card .entry-settings{margin:4px 0;gap:4px}
 .entry-card .scroll{margin:3px 0 6px}
 .entry-card caption{padding-bottom:4px}
 .entry-card .entry-calendar th:first-child{width:21%}
 .entry-card table,.entry-evidence,.entry-card .entry-links{font-size:8pt}
 .entry-card .note,.entry-card figcaption,.entry-setting{font-size:8pt}
 .entry-card :is(th,td){padding:2px 4px}
 .entry-card .entry-two{grid-template-columns:repeat(2,minmax(0,1fr))}
 .entry-card .entry-settings{grid-template-columns:repeat(3,minmax(0,1fr))}
 .entry-setting{grid-column:var(--season);grid-row:var(--site)}
 :is(.entry-calendar,.entry-index) caption{position:static;width:auto;height:auto;overflow:visible;clip-path:none}
 .entry-crop{margin-top:12px}
 .entry-crop>h3,.entry-crop>p{display:none}
 .entry-print-crops{break-inside:avoid}
 .entry-print-crops p{font-size:8.5pt;line-height:1.24;margin:3px 0;max-width:none}
 .entry-card .entry-download{display:none}}
@media print{#future-evaluation{break-before:page;padding-top:7px}
 #future-evaluation h3{margin:15px 0 6px}
 #future-evaluation p{margin-bottom:7px;max-width:none}
 #future-evaluation .lede{font-size:11pt;line-height:1.3}
 #future-evaluation .use-leads{margin:9px 0}
 #future-evaluation .use-leads article{break-inside:avoid;padding:6px 8px}
 #future-evaluation .use-leads h4{font-size:9pt;line-height:1.2}
 #future-evaluation .use-leads p{font-size:8.5pt;line-height:1.24}
 #future-evaluation :is(.use-matrix,.use-methods) table{font-size:8pt}
 #future-evaluation :is(.use-matrix,.use-methods) :is(th,td){padding:4px 5px}
 #evaluation-appendices{break-before:page}}
'

collection_section <- function(design) {
  e <- design$entries
  crops <- unique(e$species_group)
  roster <- data.frame(Crop = public_crop(crops), `Number of entries` = tabulate(match(e$species_group, crops)),
                       Entries = rep("", length(crops)), check.names = FALSE)
  cells <- matrix(esc(as.matrix(roster)), nrow(roster))
  cells[, 3] <- vapply(crops, function(crop) {
    x <- e[e$species_group == crop, ]
    labels <- sub("^([^ ]+ [^ ]+) (GBK .*)$", "<i>\\1</i> \\2", esc(x$entry_label))
    labels <- paste0('<a href="#profile-', esc(x$entry_id), '">', labels, '</a>')
    differs <- x$entry_name != x$entry_label
    labels[differs] <- paste0(labels[differs], "<small>Form identifier · ",
                              esc(x$entry_name[differs]), "</small>")
    paste0('<ul class="entry-list" role="list">', join(paste0("<li>", labels, "</li>")), "</ul>")
  }, "")
  paste0('<section id="collection"><span class="tag">01 · Study and collection atlas</span>',
    '<h2>What was evaluated and where?</h2>',
    '<p class="lede">This catalogue documents the characteristics of 39 traditional leafy vegetable entries across eight crop groups in Vihiga County, Kenya. The same named entries were evaluated in three seasons at Emmaloba in Luanda Subcounty and Essunza in Emuhaya Subcounty.</p>',
    '<p>The study records germination and field traits from vegetative growth through flowering, fruiting, seed development and post-harvest seed assessment. The two sites were deliberately selected. Comparisons describe these sites and seasons.</p>',
    report_table(site_calendar(design), "Study sites and recorded nursery sowing dates", "calendar",
      note = "These dates show the earliest and latest nursery sowing in each setting. Matching dates indicate one recorded sowing date for all batches in that setting."),
    '<h3>Nursery batches and randomized field beds</h3>',
    '<p>Each site had three complete blocks per season. Each season used new randomization and followed the same beds across field stages. Seasonal contrasts can reflect growing conditions and regenerated seed.</p>',
    design_figure(design),
    report_table(roster, "Table 1 · Evaluated entries by crop", "entries", cells,
      note = paste("The collection contains 39 entries across eight crops. GBK codes identify genebank accessions. Other entries are listed by their recorded names.",
        "The two Red stem entries use the identifiers Red stem JM for jute mallow and Red stem SP for spider plant.",
        "Emmaloba and Essunza are evaluation sites. Collection locality requires a separate provenance record.")),
    '</section>')
}

evidence_section <- function(d, p, design) {
  roles <- p$full_question_roles
  parent <- parent_matrix(d, roles, design)
  repeats <- repeat_inventory(d, p, design)
  choices <- choice_changes(d, roles)
  a <- design$assessments
  g <- design$batches
  all_assessments <- sum(a$expected) + nrow(g)
  germ_copies <- sum(!p$germination_submission_map$selected)
  germ_affected <- length(unique(p$germination_submission_map$batch_id[!p$germination_submission_map$selected]))
  leaf_excluded <- nrow(p$excluded_leaf)
  calc_revised <- sum(p$calculated_comparisons$status == "recomputed_difference")
  assert(germ_copies == 12L && germ_affected == 6L && leaf_excluded == 1L && calc_revised == 24L &&
           all_assessments == 3510L && sum(g$first_day_disagrees) == 1L,
         "Coverage and reconciliation narrative differs from the freeze.")
  statuses <- data.frame(Status = names(parent$totals), `Question records across all beds` = fmt(parent$totals),
    Meaning = c("A valid direct answer or declared sample count was recorded.",
      "The question applied and had no recorded answer.",
      "Crop or response logic did not call for this question.",
      "The crop did not have this form section.",
      "The field did not exist in that seasonal form.",
      "The field is a form calculation. Its inputs and applicability determine value availability.",
      "A question depended on a response stored in a different section."),
    check.names = FALSE)
  depths <- lapply(unique(repeats$depth$Crop), function(crop) {
    z <- repeats$depth[repeats$depth$Crop == crop, ]
    z <- z[order(z$Season, z$Site), c("Block", "Season", "Site", "Beds", "Parents", "Samples", "Depth")]
    names(z)[c(1, 4:7)] <- c("Sampling block", "Beds represented", "Sampling units",
                            "Samples retained", "Samples per sampling unit (number of units)")
    disclosure(paste(crop, "· sample counts by site and season"),
      report_table(z, esc(paste(crop, "· Retained samples by site and season")),
        note = "A sampling unit is a bed, except for individual pumpkin seeds, which are counted within sampled fruits. For example, 10 (3) means three sampling units each had ten samples."))
  })
  measured <- lapply(unique(design$entries$species_group), function(crop) {
    crop <- public_crop(crop)
    z <- repeats$coverage[repeats$coverage$Crop == crop, ]
    z <- z[order(z$Season), c("Measurement", "Section", "Season", "Beds", "Coverage")]
    names(z)[c(2, 4, 5)] <- c("Form section", "Beds represented", "Valid measurements out of samples declared")
    disclosure(paste(crop, "· repeated measurements"),
      report_table(z, esc(paste(crop, "· Coverage of repeated measurements")),
        note = "The declared count is the number of samples specified in the form. Inapplicable means the form did not request that measurement for the crop and season."))
  })
  nursery <- do.call(rbind, lapply(split(g, list(g$season, g$location), drop = TRUE), function(x) {
    data.frame(Season = x$season[1], Site = x$location[1], Batches = nrow(x),
      `Daily counts recorded` = sum(x$n_recorded_days),
      `Median days with a count per batch` = median(x$n_recorded_days),
      `Fewest days with a count in a batch` = min(x$n_recorded_days),
      `Most days with a count in a batch` = max(x$n_recorded_days), check.names = FALSE)
  }))
  daily_distribution <- nursery[, c("Season", "Site")]
  for (day in sort(unique(g$n_recorded_days))) {
    daily_distribution[[as.character(day)]] <- vapply(seq_len(nrow(nursery)), function(i) {
      sum(g$season == nursery$Season[i] & g$location == nursery$Site[i] & g$n_recorded_days == day)
    }, 0L)
  }
  basis <- data.frame(
    Trait = c("Leaf length and breadth", "Inflorescence stalk length", "Pumpkin flowering at 50%",
      "Pumpkin main vine length and number of laterals", "Spider plant pod dimensions",
      "Pumpkin seed dimensions"),
    `Season 1` = c("Individual samples", "Direct bed-level value", "Date not requested", "Direct bed-level values",
      "Dedicated pod samples not requested", "One direct dimension value per sampled fruit"),
    `Seasons 2 and 3` = c("Individual samples", "Repeated stalks within beds", "Date recorded",
      "Repeated plants within beds", "Dedicated pod repeat recorded",
      "Individual seeds measured within sampled fruits"),
    `Comparison basis` = c("Within-bed variation available in all seasons",
      "Report Season 1 values separately. Use the repeat-based bed means and within-bed variation in Seasons 2 and 3.",
      "Compare Seasons 2 and 3", "Show all seasons by recording method. Compare changes between the two repeat-based seasons.",
      "Use the dedicated pod block in Seasons 2 and 3. Keep fruit or silique records in their own block.",
      "Show direct Season 1 values separately. Compare bed means that give each fruit equal weight, and within-fruit spread, in Seasons 2 and 3."),
    check.names = FALSE)
  paste0('<section id="evidence"><span class="tag">02 · Evidence and coverage</span>',
    '<h2>Which observations support comparisons?</h2>',
    '<p class="lede">All ', fmt(all_assessments), ' applicable assessments are represented by ',
    fmt(nrow(g)), ' germination batches and ', fmt(sum(a$present)), ' field-stage records. The ', fmt(parent$totals[["Observed"]]),
    ' recorded direct field answers include declared sample counts. Every applicable direct question had an answer. Trait-level comparisons also depend on which choices were available and how samples were collected.</p>',
    stage_table(design),
    '<p class="note">† The seasonal questionnaires offered the Fruit stage for seven crop groups. For amaranth, the field schedule covered vegetative, inflorescence, seed and post-harvest assessments. The Fruit row therefore covers 156 beds per season. The 78 amaranth beds per season (',
    fmt(sum(!a$expected)), ' across three seasons) are counted in their four applicable field stages.</p>',
    coverage_tables(design),
    '<h3 id="traits">Table 2 · Trait applicability and observation coverage</h3>',
    '<p>Each field-question count uses seasonal beds. The detailed tables include direct descriptors, conditional descriptions and declared sample counts. A crop restriction can make an entire question inapplicable. A response-dependent follow-up can apply to only some beds of the same crop.</p>',
    report_table(statuses, "How to read field-question coverage", "question-status"),
    '<p class="note">The same bed contributes once to each question in the table. A blank counts as unanswered only when the form calls for an answer.</p>',
    parent$html,
    '<h4>Measured values within repeat blocks</h4>',
    '<p>Numerators count valid retained measurements. Denominators use the declared samples in the corresponding crop, season and repeat block. A block with no repeat for that crop and season does not appear in this table. Direct bed-level questions appear above. Season 1 pumpkin seed dimensions appear here at their recorded grain of one value per fruit.</p>',
    join(measured),
    '<div class="rule-note"><p>The seasonal forms specify measurement timing independently of the section used to enter it. Jute mallow leaf dimensions and plant height and breadth refer to 50% flowering. Pumpkin first flowering refers to the first female flower. Fruiting records the date at which 50% of plants had pods, siliques or fruits. Maturity refers to colour change in over 50% of plants. Pumpkin first harvest refers to commercial harvest.</p></div>',
    '<h3 id="sampling">Table 3 · Sampling depth and seasonal measurement basis</h3>',
    '<p>Every germination batch has daily cumulative counts from Day 1 through the declared last germination day. A day with no new germination within that window is a recorded observation. Across the 234 batches, the series contain 1,706 daily records and span 3 to 13 recorded days per batch.</p>',
    report_table(nursery[order(nursery$Season, nursery$Site), ], "Nursery germination counts recorded by site and season", "daily-depth",
      note = "A daily count is one cumulative germination count from one batch. The batch median, fewest and most days refer to the number of daily counts recorded for individual batches."),
    disclosure("Full distribution of recorded germination days",
      report_table(daily_distribution[order(daily_distribution$Season, daily_distribution$Site), ],
        "Number of nursery batches by days with a germination count", "daily-depth-distribution",
        note = "Each numbered column is a duration in days. Each cell counts the batches with that duration.")),
    '<p>Ten retained leaves, leaflets or blades represent each bed. Other blocks have different numbers of plants or organs, depending on the crop and the number declared for that bed. The detailed distributions retain this variation. The number of independent field units is the bed count.</p>',
    report_table(repeats$overview, "Field subsamples and the beds they represent", "field-depth"),
    '<p class="note">Beds can occur in several blocks of this table. Each repeat has a bed as its immediate parent, except the individual pumpkin seed repeat, which has a sampled fruit as its parent. Direct values are described in the measurement-basis table below.</p>',
    '<p>In Season 1, 62 of 78 amaranth beds had ten measured plants for height, and 16 beds had one to nine. Spider plant sampling depth varied in the fruit or silique block in Seasons 2 and 3 and in the separate pod block in Season 2. The two blocks represent distinct sets of records.</p>',
    depth_table(repeats$counts),
    join(depths),
    report_table(basis, "Seasonal differences in sampling and recording", "measurement-basis"),
    '<p>Eight crop-specific choices became available after Season 1. Apparent changes in response frequencies can reflect changes in what the form offered. An unavailable choice is excluded from that season’s choice-specific denominator.</p>',
    report_table(choices, "Options newly available in Seasons 2 and 3", "option-changes"),
    '<h3 id="record-reconciliation">Record reconciliation and interpretation</h3>',
    '<ul><li>Twelve exact duplicate germination submissions across six Season 2 Emmaloba batches were consolidated. Each batch contributes one complete count series.</li>',
    '<li id="extra-leaf-record">One verified extra leaf record was excluded from the Season 2 Essunza bed for Mtere 010983 in Block 1, leaving ten paired leaf measurements. The 24 revised summaries comprise 22 stored summaries that differed from the retained measurements and the length and breadth means affected by the extra record.</li>',
    '<li>First germination day is determined from the daily counts. The separately entered day differs from the daily series in <a href="#nursery-onset-note">one Livokoi batch</a>.</li>',
    '<li>The daily count validation accepts zero, although its error message says otherwise. A recorded zero is a valid cumulative count. A day with the same count as the previous day records no new germination.</li>',
    '<li>Four Season 1 Cowpea batch submissions carry an earlier form identifier. The exact deployed version is unavailable. The confirmed batch and cumulative-count definitions apply to their retained records.</li>',
    '<li>The pumpkin question for describing “Other” flesh texture was controlled by a response in a different form section. All pumpkin texture responses were “Smooth (firm)”, so none called for an “Other” description.</li></ul>',
    '<p class="note">Coverage uses the seasonal questionnaires and choice lists, the reconciled submission inventory and the retained observation counts. Descriptive characterization studies informed the full descriptor inventory and site-specific presentation. ',
    '<a href="https://doi.org/10.1155/2017/6460498">Ngomuo et al. (2017)</a> · ',
    '<a href="https://doi.org/10.1371/journal.pone.0328567">Siamey et al. (2025)</a>.</p></section>')
}

nursery_series <- function(d, design) {
  g <- design$batches
  daily <- split(d$germination_days, d$germination_days$batch_id)
  assert(setequal(names(daily), g$batch_id), "Unlinked daily germination records.")
  for (i in seq_len(nrow(g))) {
    batch <- g[i, ]
    z <- daily[[batch$batch_id]]
    z <- z[order(z$day), ]
    n <- batch$seeds_sown
    cumulative <- z$cumulative_germinated
    previous <- c(0L, head(cumulative, -1L))
    events <- cumulative - previous
    risk <- n - previous
    positive <- z$day[events > 0L]
    assert(n > 0 && identical(z$day, seq_len(nrow(z))) &&
             all(z$interval_start_day == z$day - 1L) &&
             all(events >= 0 & cumulative <= n & events == z$new_germinated) &&
             all(risk == z$at_risk_at_interval_start) &&
             isTRUE(all.equal(z$interval_germination_fraction, ifelse(risk > 0, events / risk, NA_real_))),
           "Daily cumulative counts, increments or denominators disagree.")
    assert(length(positive) > 0L && min(positive) == batch$first_positive_curve_day &&
             max(positive) == batch$last_positive_curve_day &&
             max(positive) == nrow(z) && nrow(z) == batch$last_day_declared &&
             nrow(z) == batch$last_recorded_day && max(cumulative) == batch$final_recorded_germinated &&
             isTRUE(all.equal(max(cumulative) / n, batch$final_recorded_fraction)) &&
             isTRUE(all.equal(sum(z$day * events) / sum(events), batch$mean_recorded_germination_day)) &&
             diff(range(positive)) == batch$observed_germination_span_days &&
             (min(positive) != batch$first_day_declared) == batch$first_day_disagrees,
           "Germination endpoints or timing disagree with the frozen daily counts.")
    for (population in c("sown", "recorded")) {
      denominator <- if (population == "sown") n else sum(events)
      for (pct in c(10L, 50L, 90L)) {
        prefix <- paste("t", pct, "_", population, "_", sep = "")
        hits <- which(100 * cumulative >= pct * denominator)
        right <- if (length(hits)) hits[1] else NA_integer_
        status <- if (is.na(right)) "unreached" else "reached"
        assert(status == batch[[paste0(prefix, "status")]] &&
                 identical(right, batch[[paste0(prefix, "right_day")]]) &&
                 identical(right - 1L, batch[[paste0(prefix, "left_day")]]),
               "Threshold intervals disagree with the daily counts.")
      }
    }
    daily[[batch$batch_id]] <- z
  }
  daily
}

pct <- function(x) paste0(formatC(100 * x, format = "f", digits = 1), "%")
crossing <- function(left, right) {
  out <- rep("Below threshold", length(right))
  observed <- !is.na(right)
  out[observed] <- paste("After day", left[observed], "through day", right[observed])
  out
}

nursery_curve <- function(batches, daily, horizon) {
  x <- function(day) 39 + 201 * day / horizon
  y <- function(frac) 97 - 76 * frac
  season <- unique(batches$season)
  label <- paste("Season", season)
  lines <- paste0('<line class="gridline" x1="39" x2="240" y1="', y(c(0, .5, 1)),
                  '" y2="', y(c(0, .5, 1)), '"/>')
  labels <- paste0('<text x="34" text-anchor="end" y="', y(c(0, .5, 1)) + 4,
                   '">', c("0%", "50%", "100%"), '</text>')
  ticks <- c(0L, 4L, 8L, horizon)
  tick_labels <- paste0('<text y="115" text-anchor="middle" x="', x(ticks), '">', ticks, "</text>")
  paths <- lapply(seq_len(nrow(batches)), function(i) {
    batch <- batches[i, ]
    z <- daily[[batch$batch_id]]
    class <- tolower(batch$location)
    yf <- y(z$cumulative_germinated / batch$seeds_sown)
    path <- paste("M", x(0), y(0), paste(sprintf("H %.3f V %.3f", x(z$day), yf), collapse = " "))
    paste0('<path class="trace ', class, '" d="', path, '"/>')
  })
  marks <- lapply(rev(seq_len(nrow(batches))), function(i) {
    batch <- batches[i, ]
    class <- tolower(batch$location)
    # The larger hollow Essunza endpoint stays visible behind a coincident filled point.
    paste0('<circle class="finish ', class, '" cx="', x(batch$last_recorded_day),
           '" cy="', y(batch$final_recorded_fraction), '" r="',
           if (class == "essunza") 4.5 else 2.9, '"/>')
  })
  paste0('<figure class="nursery-panel"><figcaption>', label,
    '</figcaption><span class="nursery-y-mobile" aria-hidden="true">Germination (% of seeds sown)</span>',
    '<svg viewBox="0 0 250 133" role="img" aria-label="', label,
    ' cumulative percentage of seeds sown at Emmaloba and Essunza. Exact counts appear in the daily records.">',
    join(lines), join(labels), join(tick_labels), join(paths), join(marks),
    '<text x="139" y="130" text-anchor="middle">Days after sowing</text></svg></figure>')
}

nursery_tiles <- function(g, entries, sites, index) {
  z <- data.frame(Entry = entries$entry_name, check.names = FALSE)
  batches <- list()
  for (s in 1:3) {
    for (site in sites) {
      b <- g[g$location == site & g$season == s, ]
      b <- b[match(entries$entry_id, b$entry_id), ]
      z[[paste("Season", s, "·", site)]] <- pct(b$final_recorded_fraction)
      batches[[length(batches) + 1L]] <- b
    }
  }
  cells <- matrix(esc(as.matrix(z)), nrow(z))
  for (i in seq_along(batches)) {
    b <- batches[[i]]
    timing <- paste0("First ", b$first_positive_curve_day, " · Last ", b$last_positive_curve_day)
    cells[, i + 1L] <- paste0('<span class="nursery-tile" style="--shade:',
      sprintf("%.3f", .06 + .52 * b$final_recorded_fraction), '"><b>',
      cells[, i + 1L], '</b><small>', timing, '</small></span>')
  }
  crop <- public_crop(entries$species_group[1])
  note <- paste("Each cell shows the percentage of seeds sown that germinated by the last count.",
    "First and Last identify the days after sowing when new germination was first and last counted.")
  sub('<table ', '<table class="nursery-tiles" ', report_table(z,
    paste(esc(crop), "· Germination percentage and timing by entry and nursery batch"),
    paste0("nursery-tiles-", index), cells, trimws(note)),
    fixed = TRUE)
}

nursery_entry <- function(b, daily, horizon, index, featured = FALSE) {
  b <- b[order(b$season, b$location), ]
  entry <- paste0(esc(b$entry_name[1]), " (", esc(public_crop(b$species_group[1])), ")")
  plot <- join(lapply(1:3, function(s) nursery_curve(b[b$season == s, ], daily, horizon)))
  legend <- '<p class="nursery-legend"><b>● Emmaloba · solid</b><b>○ Essunza · dashed</b></p>'
  b_label <- paste("Season", b$season, "·", b$location)
  endpoint <- data.frame(Batch = b_label, `Sowing date` = format(b$sowing_date, "%d %b %Y"),
    `Seeds sown` = b$seeds_sown, `Seeds germinated by last count` = b$final_recorded_germinated,
    `Seeds with no germination recorded` = b$seeds_sown - b$final_recorded_germinated,
    `Germination by last count (% of seeds sown)` = pct(b$final_recorded_fraction),
    `First germination day` = b$first_positive_curve_day,
    `Last day with a germination count` = b$last_recorded_day, check.names = FALSE)
  timing <- data.frame(Batch = b_label,
    `10% of seeds sown` = crossing(b$t10_sown_left_day, b$t10_sown_right_day),
    `50% of seeds sown` = crossing(b$t50_sown_left_day, b$t50_sown_right_day),
    `90% of seeds sown` = crossing(b$t90_sown_left_day, b$t90_sown_right_day),
    `50% of recorded germinants` = crossing(b$t50_recorded_left_day, b$t50_recorded_right_day),
    `Days between first and last new germination` = b$observed_germination_span_days, check.names = FALSE)
  records <- do.call(rbind, lapply(seq_len(nrow(b)), function(i) {
    z <- daily[[b$batch_id[i]]]
    data.frame(Batch = b_label[i], Day = z$day,
      `Cumulative count` = z$cumulative_germinated, `New germinants` = z$new_germinated,
      `Seeds remaining at start` = z$at_risk_at_interval_start,
      `Germinated in interval (%)` = ifelse(is.na(z$interval_germination_fraction), "Inapplicable",
                                        pct(z$interval_germination_fraction)), check.names = FALSE)
  }))
  mean_time <- data.frame(Batch = b_label,
    `Mean germination time among recorded germinants (days)` =
      formatC(b$mean_recorded_germination_day, format = "f", digits = 1), check.names = FALSE)
  endpoint_note <- paste("Days are measured from sowing. First germination day is the first day on which the",
    "cumulative count increased. Seeds with no germination recorded are counted at the end of the batch’s record.")
  paste0('<figure class="nursery-figure"><figcaption><b>',
    if (featured) 'Figure 3 · ' else "", 'Cumulative germination for ', entry,
    ' across six nursery batches</b><br>Each panel shows one batch from Emmaloba and one from Essunza in the named season. ',
    'End markers show each batch’s last germination count.</figcaption>',
    legend, '<div class="nursery-plots"><span class="nursery-y-label" aria-hidden="true">',
    'Germination (% of seeds sown)</span>', plot, '</div></figure><div class="nursery-records">',
    sub('<table ', '<table class="nursery-support" ', report_table(endpoint,
      paste(entry, "· Sowing, germination counts and first and last days by nursery batch"),
      paste0("nursery-batches-", index), note = trimws(endpoint_note)), fixed = TRUE),
    sub('<table ', '<table class="nursery-support" ', report_table(timing,
      paste(entry, "· Time to germination thresholds by nursery batch"),
      paste0("nursery-timing-", index),
      note = paste("Days are counted from sowing. “After day 3 through day 4” means the Day 3 count was below",
        "the threshold and the Day 4 count reached it. “Below threshold” means the final count was below the target.",
        "Recorded germinants are the seeds that had germinated by the last count.")), fixed = TRUE),
    disclosure("Mean germination time and daily counts", c(
      report_table(mean_time, paste(entry, "· Mean germination time by nursery batch"),
        paste0("nursery-mean-", index),
        note = paste("The mean is calculated only for seeds that germinated within the recorded window.",
          "Each newly germinated seed is assigned to the day it was counted.",
          "Using the midpoint between consecutive daily counts instead would lower each mean by half a day.")),
      report_table(records,
      paste(entry, "· Daily germination counts for six nursery batches"), paste0("nursery-daily-", index),
      note = "The interval percentage uses the seeds still ungerminated at the start of that day’s interval."))), "</div>")
}

nursery_entry_test <- function(x) {
  x <- droplevels(x)
  quiet_fit <- function(formula) {
    warned <- FALSE
    fit <- withCallingHandlers(
      stats::glm(formula, data = x, family = stats::quasibinomial()),
      warning = function(w) {
        warned <<- TRUE
        invokeRestart("muffleWarning")
      })
    if (warned || !fit$converged || fit$boundary || fit$rank != length(stats::coef(fit))) NULL else fit
  }
  reduced <- quiet_fit(cbind(germinated, remaining) ~ environment)
  full <- quiet_fit(cbind(germinated, remaining) ~ environment + entry)
  if (is.null(reduced) || is.null(full)) return(NULL)
  dispersion <- summary(full)$dispersion
  if (!is.finite(dispersion) || dispersion <= 0) return(NULL)
  test <- stats::anova(reduced, full, test = "F")
  list(fit = full, p = test[["Pr(>F)"]][2], df = full$df.residual, dispersion = dispersion)
}

nursery_entry_differences <- function(test, x) {
  fit <- test$fit
  grid <- expand.grid(environment = levels(x$environment), entry = levels(x$entry),
                      KEEP.OUT.ATTRS = FALSE)
  mat <- stats::model.matrix(~ environment + entry, grid, contrasts.arg = fit$contrasts,
                            xlev = fit$xlevels)
  prob <- stats::plogis(drop(mat %*% stats::coef(fit)))
  weights <- sweep(mat, 1, prob * (1 - prob), "*")
  averages <- tapply(prob, grid$entry, mean)
  gradients <- rowsum(weights, grid$entry, reorder = FALSE) / nlevels(x$environment)
  pair <- utils::combn(levels(x$entry), 2)
  effect <- unname(averages[pair[1, ]] - averages[pair[2, ]])
  delta <- gradients[pair[1, ], , drop = FALSE] - gradients[pair[2, ], , drop = FALSE]
  se <- sqrt(rowSums((delta %*% stats::vcov(fit)) * delta))
  critical <- stats::qt(1 - .05 / (2 * ncol(pair)), df = test$df)
  data.frame(`First entry` = pair[1, ], `Second entry` = pair[2, ],
    `Estimated difference (percentage points)` = sprintf("%+.1f", 100 * effect),
    `Lower 95% confidence limit` = sprintf("%+.1f", 100 * (effect - critical * se)),
    `Upper 95% confidence limit` = sprintf("%+.1f", 100 * (effect + critical * se)),
    check.names = FALSE)
}

nursery_comparisons <- function(g, design, structured = FALSE) {
  x <- data.frame(crop = g$species_group, entry = factor(g$entry_name),
    environment = factor(paste(g$location, g$season)), germinated = g$final_recorded_germinated,
    remaining = g$seeds_sown - g$final_recorded_germinated, fraction = g$final_recorded_fraction)
  crops <- unique(design$entries$species_group)
  groups <- lapply(crops, function(crop) droplevels(x[x$crop == crop, ]))
  min_residual_df <- 10L
  dfs <- vapply(groups, function(z) {
    if (nlevels(z$entry) < 2L) return(NA_integer_)
    nrow(z) - qr(stats::model.matrix(~ environment + entry, z))$rank
  }, 0L)
  eligible <- which(!is.na(dfs) & dfs >= min_residual_df)
  tests <- lapply(groups[eligible], nursery_entry_test)
  estimable <- vapply(tests, function(z) !is.null(z) && is.finite(z$p), TRUE)
  tested <- eligible[estimable]
  tests <- tests[estimable]
  p <- vapply(tests, function(z) z$p, 0)
  adjusted <- stats::p.adjust(p, "holm", n = length(eligible))
  # Sensitivity checks use the same prespecified test family and threshold.
  linear <- vapply(groups[tested], function(z) {
    null <- stats::lm(fraction ~ environment, z)
    full <- stats::lm(fraction ~ environment + entry, z)
    stats::anova(null, full)[["Pr(>F)"]][2]
  }, 0)
  deletion <- vapply(levels(x$environment), function(env) {
    vapply(groups[tested], function(z) {
      t <- nursery_entry_test(z[z$environment != env, ])
      if (is.null(t)) NA_real_ else t$p
    }, 0)
  }, numeric(length(tested)))
  sensitivity <- matrix(apply(cbind(linear, deletion), 2, stats::p.adjust,
    method = "holm", n = length(eligible)), nrow = length(tested))
  colnames(sensitivity) <- c("Equal weight per batch", levels(x$environment))
  sensitive <- rowSums(is.na(sensitivity) | (sensitivity < .05) != (adjusted < .05)) > 0L
  results <- data.frame(Crop = public_crop(crops), Entries = vapply(groups, function(z) nlevels(z$entry), 0L),
    Batches = vapply(groups, nrow, 0L), `Adjusted p-value` = "Descriptive only",
    `Interpretation` = ifelse(is.na(dfs), "One entry", ifelse(dfs < min_residual_df,
      "Limited batch-level replication", "Model did not pass fit checks")), check.names = FALSE)
  results[tested, 4] <- format.pval(adjusted, digits = 3, eps = .001)
  results[tested, 5] <- ifelse(sensitive, "Result sensitive to model or omitted site-season",
    ifelse(adjusted < .05, "Evidence of entry differences", "Limited evidence of entry differences"))
  if (structured) {
    contrasts <- lapply(seq_along(tested), function(i)
      nursery_entry_differences(tests[[i]], groups[[tested[i]]]))
    names(contrasts) <- public_crop(crops[tested])
    return(list(results = results, residual_df = unname(dfs),
      adjusted = setNames(as.list(adjusted), names(contrasts)),
      sensitivity = setNames(lapply(seq_along(tested), function(i)
        as.list(sensitivity[i, ])), names(contrasts)), contrasts = contrasts))
  }
  tables <- lapply(seq_along(tested), function(i) {
    crop <- public_crop(crops[tested[i]])
    z <- nursery_entry_differences(tests[[i]], groups[[tested[i]]])
    disclosure(paste(crop, "· Estimated differences between entries"),
      report_table(z, paste(esc(crop), "· Estimated germination differences between entries"),
        paste0("nursery-entry-contrasts-", tested[i]),
        note = paste("Each difference is the first entry minus the second, averaged with equal weight across the six site-seasons.",
          "The approximate 95% confidence limits use a Bonferroni adjustment across all entry pairs within this crop.")))
  })
  n_detected <- sum(adjusted < .05)
  pumpkin <- match("Pumpkin", crops[tested])
  pumpkin_note <- if (!is.na(pumpkin) && adjusted[pumpkin] >= .05 &&
                     isTRUE(sensitivity[pumpkin, "Essunza 2"] < .05)) {
    paste0('<p>Pumpkin had the smallest adjusted p-value in the full analysis (',
      formatC(adjusted[pumpkin], digits = 3, format = "f"), '). It fell to ',
      formatC(sensitivity[pumpkin, "Essunza 2"], digits = 3, format = "f"),
      ' when Season 2 at Essunza was omitted. The entry test for pumpkin was sensitive to that set of batches.</p>')
  } else ""
  paste0('<h3 id="nursery-entry-comparison">Do entries differ within a crop?</h3>',
    '<p>One germination batch per entry and site-season contributed its germinated count and the number of seeds sown. ',
    'A quasibinomial model estimated entry differences within each crop, accounting for the six site-seasons and allowing for extra variation among batches. ',
    n_detected, ' of ', length(tested), ' tested crops met the adjusted significance threshold of 0.05. ',
    'The estimates and confidence limits below show the size and precision of the differences.</p>',
    report_table(results, "Table 4A · Overall tests for within-crop entry differences in nursery germination",
      "nursery-test-results", note = paste("P-values from the overall F tests are Holm-adjusted across the eligible crops. The reporting rule requires at least ten batch-level residual degrees of freedom.",
        "Sensitivity checks repeat the analysis with equal weight per batch and after omitting each site-season in turn.")),
    '<p class="note">The tests refer to the percentage germinated by each batch’s last recorded count. ',
    'Each entry has one batch at each site-season. The model estimates an overall entry difference across the six settings.</p>',
    pumpkin_note, join(tables))
}

nursery_site_comparison <- function(g, design) {
  a <- g[g$location == "Emmaloba", ]
  b <- g[g$location == "Essunza", ]
  b <- b[match(key(a$entry_id, a$season), key(b$entry_id, b$season)), ]
  assert(nrow(a) == 117L && !anyNA(b$entry_id) && all(a$entry_id == b$entry_id),
         "Incomplete site pairing by entry and season.")
  difference <- a$final_recorded_fraction - b$final_recorded_fraction
  endpoint_direction <- sign(a$final_recorded_germinated * b$seeds_sown -
                              b$final_recorded_germinated * a$seeds_sown)
  timing_direction <- sign(a$t50_recorded_right_day - b$t50_recorded_right_day)
  agreement <- endpoint_direction * timing_direction
  point <- function(z) {
    rounded <- round(100 * z, 1)
    ifelse(rounded == 0, "0.0", sprintf("%+.1f", rounded))
  }
  crops <- unique(design$entries$species_group)
  summary <- do.call(rbind, lapply(crops, function(crop) {
    i <- a$species_group == crop
    data.frame(Crop = public_crop(crop), `Matched pairs` = sum(i),
      `Season 1` = point(median(difference[i & a$season == 1L])),
      `Season 2` = point(median(difference[i & a$season == 2L])),
      `Season 3` = point(median(difference[i & a$season == 3L])),
      `All seasons` = point(median(difference[i])), check.names = FALSE)
  }))
  medians <- matrix(as.numeric(as.matrix(summary[, 3:6])), nrow(summary))
  changed <- sum(apply(medians[, 1:3, drop = FALSE], 1, function(row) any(row < 0) && any(row > 0)))
  details <- lapply(seq_along(crops), function(j) {
    i <- which(a$species_group == crops[j])
    i <- i[order(a$entry_name[i], a$season[i])]
    z <- data.frame(Entry = a$entry_name[i], Season = a$season[i],
      `Emmaloba germination` = pct(a$final_recorded_fraction[i]),
      `Essunza germination` = pct(b$final_recorded_fraction[i]),
      `Emmaloba minus Essunza (percentage points)` = point(difference[i]),
      `Half of recorded germinants reached by day, Emmaloba` = a$t50_recorded_right_day[i],
      `Half of recorded germinants reached by day, Essunza` = b$t50_recorded_right_day[i],
      check.names = FALSE)
    crop <- public_crop(crops[j])
    disclosure(paste(crop, "· Matched nursery batches"),
      report_table(z, paste(esc(crop), "· Germination at Emmaloba and Essunza by entry and season"),
        paste0("nursery-site-pairs-", j),
        note = paste("Each site percentage uses the seeds sown and final count for that site’s batch.",
          "Each timing column gives the first count day on which the batch reached half of its own final count.")))
  })
  cells <- matrix(esc(as.matrix(summary)), nrow(summary))
  for (j in 3:6) {
    values <- medians[, j - 2L]
    direction <- ifelse(values > 0, "emmaloba", ifelse(values < 0, "essunza", "tie"))
    cells[, j] <- paste0('<span class="site-value ', direction, '" style="--shade:',
      sprintf("%.3f", .10 + .48 * abs(values) / max(abs(medians))), '">', cells[, j], '</span>')
  }
  example <- which(a$entry_name == "Green stem" & a$season == 3L)
  pairs <- data.frame(crop = a$species_group, entry_name = a$entry_name, context = paste("Season", a$season),
    x = 100 * difference, y = a$t50_recorded_right_day - b$t50_recorded_right_day,
    season = a$season, shape = c("circle", "diamond", "triangle")[a$season])
  ticks <- list(x = pretty(range(pairs$x, 0), n = 4), y = pretty(range(pairs$y, 0), n = 4))
  palette <- c("#266f5f", "#a8601e", "#7560a0")
  pair_plot <- disclosure("Plot of final germination and timing differences for all 117 matched pairs",
    paste0('<figure id="nursery-site-extent-pace"><figcaption><b>Recorded germination and timing · Emmaloba minus Essunza</b><br>',
      'Each point compares the two batches for one entry and season. To the right of zero, Emmaloba recorded a higher final percentage. ',
      'Below zero, Emmaloba reached half of its own recorded germinants by an earlier count day. The scales are shared across crops. ',
      'Equal differences can overlap. The tables below give every pair. ',
      reference_line_key("Zero difference on the corresponding axis."), '</figcaption>',
      '<div class="leaf-key"><span><b style="color:#266f5f">●</b> Season 1</span>',
      '<span><b style="color:#a8601e">◆</b> Season 2</span><span><b style="color:#7560a0">▲</b> Season 3</span></div>',
      '<div class="arch-panels arch-three">', join(lapply(crops, function(crop) {
        z <- pairs[pairs$crop == crop, ]
        architecture_plane(z, public_crop(crop),
          list(x = "Final germination difference (pp)", y = "Timing difference (days)"),
          ticks, palette[z$season])
      })), '</div><p class="note">pp = percentage points. Timing differences use the count day at the upper end of each crossing interval.</p></figure>'))
  paste0('<h3 id="nursery-site-comparison">How did the two sites compare?</h3>',
    '<p>Each pair compares Emmaloba and Essunza batches for the same entry in the same season. ',
    'These pairs compare the batches as observed, with their respective sowing dates and seed history. ',
    'The median difference changed direction across seasons in ', changed, ' of ', length(crops), ' crop groups.</p>',
    report_table(summary, "Table 4B · Median paired germination differences between the two nursery sites",
      "nursery-sites", cells, note = paste("Values are percentage points. Green positive values indicate higher recorded germination at Emmaloba.",
        "Brown negative values indicate higher recorded germination at Essunza.",
        "Each season uses one pair per entry. The all-seasons column uses all entry-season pairs for that crop.")),
    '<p>Of the ', sum(endpoint_direction != 0L), ' pairs with different final percentages, the batch with the higher percentage reached half of its own recorded germinants by an earlier count day in ',
    sum(agreement < 0L), ' pairs, by a later count day in ', sum(agreement > 0L), ', and by the same count day in ',
    sum(endpoint_direction != 0L & timing_direction == 0L), '.</p>',
    '<p>For example, both Season 3 Green stem (jute mallow) batches had ', a$seeds_sown[example],
    ' seeds sown and ended on Day ', a$last_recorded_day[example], '. Emmaloba recorded ',
    pct(a$final_recorded_fraction[example]), ' germination and reached half of its final count by Day ',
    a$t50_recorded_right_day[example], '. Essunza recorded ', pct(b$final_recorded_fraction[example]),
    ' and reached half of its final count by Day ', b$t50_recorded_right_day[example], '.</p>',
    pair_plot, join(details))
}

nursery_section <- function(d, design) {
  g <- design$batches
  daily <- nursery_series(d, design)
  e <- design$entries
  horizon <- max(g$last_recorded_day)
  p50 <- g$t50_sown_status == "reached"
  p90 <- g$t90_sown_status == "reached"
  row <- function(crop) {
    z <- g[g$species_group == crop, ]
    data.frame(Crop = public_crop(crop), Entries = length(unique(z$entry_id)), `Nursery batches` = nrow(z),
      `Median germination by last count (% of seeds sown)` = pct(median(z$final_recorded_fraction)),
      `Median first germination day` = median(z$first_positive_curve_day),
      `Median last day with a germination count` = median(z$last_recorded_day),
      `Batches reaching at least 50% of seeds sown` = sum(z$t50_sown_status == "reached"),
      `Batches reaching at least 90% of seeds sown` = sum(z$t90_sown_status == "reached"),
      check.names = FALSE)
  }
  crops <- unique(e$species_group)
  overview <- do.call(rbind, lapply(crops, row))
  overview[5:6] <- lapply(overview[5:6], format, trim = TRUE, drop0trailing = TRUE)
  cells <- matrix(esc(as.matrix(overview)), nrow(overview))
  for (j in 7:8) {
    fraction <- overview[[j]] / overview[["Nursery batches"]]
    cells[, j] <- paste0('<span class="batch-share" style="--shade:', sprintf("%.3f", .05 + .46 * fraction),
      '">', pct(fraction), '<small>', overview[[j]], ' of ', overview[["Nursery batches"]],
      ' batches</small></span>')
  }
  focus <- g[g$first_day_disagrees, ]
  assert(nrow(focus) == 1L && focus$entry_name == "Livokoi" && focus$location == "Essunza" &&
           focus$season == 1L && focus$first_day_declared == 2L && focus$first_positive_curve_day == 3L,
         "The example batch does not match the documented discrepancy.")
  focus_idx <- match(focus$entry_id, e$entry_id)
  atlas <- lapply(seq_along(crops), function(i) {
    crop <- crops[i]
    idx <- which(e$species_group == crop)
    records <- lapply(idx, function(j) {
      if (j == focus_idx) return('<p class="note"><a href="#nursery-example">Livokoi curves and batch records</a> are shown above.</p>')
      disclosure(paste(e$entry_name[j], "· Six nursery batches"),
        nursery_entry(g[g$entry_id == e$entry_id[j], ], daily, horizon, j),
        paste0("nursery-profile-", e$entry_id[j]))
    })
    disclosure(paste(public_crop(crop), "·", length(idx), if (length(idx) == 1L) "entry" else "entries"),
      c(nursery_tiles(g, e[idx, ], names(design$sites), i), records))
  })
  paste0('<section id="nursery"><span class="tag">03 · Nursery germination</span>',
    '<h2>How much germination was recorded, and when?</h2>',
    '<p class="lede">All 39 entries have six germination batches, one at each site in each season. Across the ',
    fmt(nrow(g)), ' batches, recorded final germination ranged from ', paste(pct(range(g$final_recorded_fraction)), collapse = " to "),
    ', with a median of ', pct(median(g$final_recorded_fraction)), ' per batch. ',
    fmt(sum(g$final_recorded_fraction == 1)), ' batches recorded germination for every seed sown.</p>',
    '<p>Each batch percentage divides the cumulative count on its last recorded day by its own number of seeds sown. Batch sizes were ',
    paste(sort(unique(g$seeds_sown)), collapse = ", "), ' seeds, and each batch contributes one percentage to the median. ',
    'The seasonal forms record cumulative counts from Day 1 through the declared last germination day. The shortest batch record covered ',
    min(g$last_recorded_day), ' days and the longest covered ', horizon,
    ' days. In every batch, the final count was on the declared last day and included new germination. ',
    'Day 0 in the figures is the sowing baseline. Each percentage describes germination recorded within that batch’s window. The series ends at the last recorded germination. Any subsequent tray monitoring falls outside this series.</p>',
    report_table(overview, "Table 4 · Nursery germination by crop", "nursery-summary", cells,
      paste("Days are counted from sowing. Each median gives equal weight to every batch within the crop.",
        "The two shaded columns show the percentage of batches that reached the stated germination target.",
        "Darker cells indicate a larger share of batches.")),
    '<p class="mobile-note note">Scroll wide tables horizontally to see all columns.</p>',
    '<p class="note">The median first germination day uses the first increase in each batch’s cumulative count. ',
    'The median last day uses the day of each batch’s final count. A median between two whole days can be a half day.</p>',
    '<p>All batches reached 10% of seeds sown. ', fmt(sum(p50)), ' of ', fmt(nrow(g)),
    ' reached 50%, and ', fmt(sum(p90)), ' reached 90%. Pumpkin ranged from 10.0% to 86.7% across its 30 batches. ',
    'Each of the six Ethiopian kales batches represents the same entry. Sowing dates and regenerated seed lots varied across seasons, so the observed contrasts reflect the batches and environments studied.</p>',
    '<h3 id="nursery-atlas">Germination curves and batch records</h3>',
    '<p>Each curve represents a single nursery batch. The panels use the same day and percentage scales for every entry, so the curves can be compared directly. ',
    'The lines step at each daily count and stop at each batch’s final recorded count.</p>',
    '<div class="nursery-highlight" id="nursery-example"><h4>Livokoi (amaranth) · Worked example</h4>',
    '<p>Livokoi is one of the 13 amaranth entries. This example shows all six Livokoi batches, one from Emmaloba and one from Essunza in each of the three seasons.</p>',
    '<p>In Season 2 at Emmaloba, half of the recorded germinants had appeared by Day 4. Half of all seeds sown was reached by Day 9. The two timings answer different questions about the same batch.</p>',
    nursery_entry(g[g$entry_id == focus$entry_id, ], daily, horizon, focus_idx, featured = TRUE), '</div>',
    '<aside class="rule-note" id="nursery-onset-note"><p><b>Livokoi first germination day at Essunza in Season 1.</b> The separately entered onset was Day 2 after sowing. The cumulative count was zero on Day 2, 25 on Day 3 and 76 of 81 seeds on Day 4, the final day with recorded germination. The catalogue uses Day 3, the first day with a positive count, consistently for this batch’s timing. Both source records are preserved.</p></aside>',
    '<h4>Germination profiles for all 39 entries</h4><p class="note">Expand a crop for its entry-by-batch table. Darker cells show a higher percentage of seeds germinated by the final count. Open an entry for its own curves and exact batch records.</p>',
    '<p class="mobile-note note">Scroll wide tables horizontally to see all columns.</p>', join(atlas),
    nursery_comparisons(g, design), nursery_site_comparison(g, design),
    '<p class="note">Reporting extent separately from pace and describing threshold timing as observation intervals follow published germination methods. ',
    '<a href="https://doi.org/10.1002/ppp3.10378">Mattana et al. (2023)</a> · ',
    '<a href="https://doi.org/10.1017/wsc.2022.8">Onofri et al. (2022)</a>.</p></section>')
}

field_descriptor_data <- function(d, p, design, section) {
  roles <- p$full_question_roles
  questions <- lapply(roles, function(form) {
    names(Filter(function(role) role$table == section &&
      grepl("^select_(one|multiple) ", role$type), form))
  })
  q <- questions[[1]]
  assert(all(vapply(questions, identical, TRUE, q)), "Seasonal descriptor inventories differ.")
  labels <- question_labels(roles, q)
  refinements <- setNames(c(
    "Spines on stems and leaves", "Tendrils", "Plant type", "Branching pattern", "Leaf colour",
    "Stem colour", "Leaf or leaflet shape", "Upper leaf blade colour", "Leaf blade lobing",
    "Inflorescence stalk colour", "Flower colour", "Flowering stalk branching habit",
    "Time of day of flowering", "Recorded sex category"),
    c("spines", "tendril", "plant_type", "branching_index", "leaf_color", "stem_color",
      "leaf_shape", "leaf_blade_color", "leaf_blade_lobes", "stalk_color", "flower_color",
      "flower_branching_habit", "flowering_time", "sex_type"))
  known <- intersect(q, names(refinements))
  labels[known] <- refinements[known]
  multi <- q[vapply(q, function(n) startsWith(roles[[1]][[n]]$type, "select_multiple "), TRUE)]
  avail <- d$choice_availability[d$choice_availability$question %in% q, ]
  assert(!any(grepl(" + ", avail$option, fixed = TRUE)), "A colour choice conflicts with the combination separator.")
  status <- d$field_question_status[d$field_question_status$question %in% q, ]
  b <- design$beds[match(status$bed_id, design$beds$bed_id), ]
  assert(!anyNA(b$bed_id) && nrow(status) == nrow(b) &&
           nrow(status) == nrow(design$beds) * length(q) &&
           !anyDuplicated(key(status$bed_id, status$question)), "Incomplete descriptor question coverage.")
  domains <- unique(avail[, c("season", "species_group", "question", "question_applicable")])
  applicable <- domains$question_applicable[match(key(b$season, b$species_group, status$question),
    with(domains, key(season, species_group, question)))]
  assert(!anyNA(applicable) && all(status$status[applicable] == "observed_valid") &&
           all(status$status[!applicable] %in% c("structural_not_applicable", "stage_not_applicable")),
         "Descriptor answers do not match questionnaire applicability.")
  offered <- avail[avail$offered, ]
  options <- split(offered$option, with(offered, key(species_group, question, season)))
  b <- b[applicable, ]
  status <- status[applicable, ]
  answers <- cbind(b[, c("bed_id", "entry_name", "species_group", "season", "location", "block")],
                   question = status$question)
  sets <- d$categorical_answers
  flags <- d$categorical_selections
  is_multi <- answers$question %in% multi
  a <- match(key(answers$bed_id, answers$question), key(sets$bed_id, sets$question))
  assert(!anyNA(a[is_multi]) && !anyDuplicated(key(sets$bed_id, sets$question)),
         "Missing or duplicate canonical descriptor selections.")
  by_bed_question <- split(flags[flags$question %in% multi, ],
    with(flags[flags$question %in% multi, ], key(bed_id, question)))
  answers$selected <- lapply(seq_len(nrow(answers)), function(i) {
    n <- answers$question[i]
    allowed <- options[[key(answers$species_group[i], n, answers$season[i])]]
    if (is_multi[i]) {
      values <- jsonlite::fromJSON(sets$selection_set[a[i]])
      indicators <- by_bed_question[[key(answers$bed_id[i], n)]]
      assert(length(values) == sets$n_selected[a[i]] && !anyDuplicated(indicators$option) &&
               !anyNA(indicators$selected) && setequal(indicators$option, allowed) &&
               setequal(values, indicators$option[indicators$selected]),
             "Colour selection set disagrees with seasonal offered choices or indicators.")
    } else {
      values <- b[[n]][i]
    }
    assert(length(values) > 0L && !anyNA(values) && !anyDuplicated(values) && all(values %in% allowed),
           "Descriptor answer is outside the offered choices.")
    values
  })
  answers$state <- vapply(answers$selected, function(z) paste(sort(z, method = "radix"), collapse = " + "), "")
  answers <- answers[order(match(answers$entry_name, design$entries$entry_name), answers$season,
                           answers$location, answers$block), ]
  if (section == "vegetative") {
    other <- c("os_growth_habit", "os_leaf_shape")
    other_status <- d$field_question_status[d$field_question_status$question %in% other, ]
    assert(nrow(other_status) == 2L * nrow(design$beds) &&
             all(other_status$status == "structural_not_applicable") &&
             !any(d$other_specifications$question %in% other),
           "Vegetative Other descriptions require review before reporting.")
  }
  list(answers = answers, options = options, labels = labels, multi = multi)
}

vegetative_patterns <- function(z) {
  by_entry <- split(z, with(z, key(species_group, question, entry_name)))
  do.call(rbind, lapply(by_entry, function(x) {
    by_env <- split(x, key(x$season, x$location))
    assert(length(by_env) == 6L && all(vapply(by_env, function(y)
      identical(sort(as.integer(y$block)), 1:3), TRUE)), "Incomplete vegetative replicate grid.")
    split_count <- sum(vapply(by_env, function(y) length(unique(y$state)) > 1L, TRUE))
    distinct <- length(unique(x$state))
    data.frame(crop = x$species_group[1], question = x$question[1], entry = x$entry_name[1],
      split_groups = split_count, pattern = if (distinct == 1L) 1L else if (split_count == 0L) 2L else 3L)
  }))
}

descriptor_legend <- function(labels, codes, colours, colour_descriptor = FALSE) {
  swatches <- if (colour_descriptor) vapply(colours, function(palette) {
    if (length(palette) == 1L) return(palette)
    stops <- rep(seq(0, 100, length.out = length(palette) + 1L), each = 2)
    paste0("linear-gradient(90deg,", paste(rep(palette, each = 2),
      paste0(stops[-c(1, length(stops))], "%"), collapse = ","), ")")
  }, "") else colours
  paste0('<div class="descriptor-legend">', join(paste0('<span><b',
    if (colour_descriptor) ' class="colour-chip"' else "", ' style="background:',
    swatches, '">', codes, '</b>', esc(labels), '</span>')), '</div>')
}

colour_descriptors <- c("stem_color", "leaf_color", "leaf_blade_color", "stalk_color", "flower_color",
  "fruit_color", "fruit_color_phy_ripe", "silique_color", "pod_color", "seed_color", "flesh_color")

descriptor_hues <- function(states) {
  named <- c(Green = "#4c874b", Purple = "#674287", "Dark green" = "#285d39",
    "Light green" = "#92ba6f", "Red purple" = "#91365e", "Greenish-purple" = "#786480",
    "Purple green" = "#73617c", "Light-green" = "#92ba6f", "Dark purple" = "#492c63",
    Brown = "#855333", Red = "#a63f3e", "Yellow green" = "#a9b94a", "Pale green" = "#bbcf99",
    "Yellow-green" = "#a9b94a", "Red green" = "#79734b", "Mauve-pink" = "#b36e98",
    "Pale yellow" = "#f1db82", Pink = "#e497b4", Violet = "#7963a8",
    White = "#f8f8ed", Yellow = "#e0ae29", Orange = "#dc8a40", "Rose red" = "#b54763",
    Intermediate = "#6a7370", Black = "#293037", "Purple black" = "#392a44",
    "Purple-Green" = "#73617c", "Dark brown" = "#61412e", "Pale brown" = "#bf925f",
    Mixture = "#6a7370", Cream = "#eee0b8", Golden = "#bf8a29", "Shiny black" = "#20242b",
    "Brown and tan" = "#a77952", "Red brown" = "#8a483d", "Grey black" = "#4c5156", Grey = "#858b8d")
  lapply(strsplit(states, " + ", fixed = TRUE), function(labels) {
    assert(all(labels %in% names(named)), "Review the display swatch for an unmapped recorded colour.")
    unname(named[labels])
  })
}

plant_type_legend <- function(labels, codes, colours) {
  silhouettes <- c(
    Upright = '<path d="M36 41V12M36 41C34 32 30 24 28 18M36 41C38 32 42 24 44 18"/>
      <ellipse cx="36" cy="9" rx="3" ry="5"/><ellipse cx="26" cy="16" rx="3" ry="5" transform="rotate(-24 26 16)"/>
      <ellipse cx="46" cy="16" rx="3" ry="5" transform="rotate(24 46 16)"/>',
    Spread = '<path d="M36 41V12M36 41C29 31 21 27 12 26M36 41C43 31 51 27 60 26"/>
      <ellipse cx="36" cy="9" rx="3" ry="5"/><ellipse cx="9" cy="25" rx="5" ry="3" transform="rotate(16 9 25)"/>
      <ellipse cx="63" cy="25" rx="5" ry="3" transform="rotate(-16 63 25)"/>'
  )
  assert(setequal(labels, names(silhouettes)), "Spider plant type legend does not match the recorded classes.")
  paste0('<div class="descriptor-legend plant-type-key">', join(paste0(
    '<div class="plant-type-class"><svg viewBox="0 0 72 48" aria-hidden="true" focusable="false">',
    '<path d="M20 42H52" fill="none" stroke="#859b90" stroke-width="1.4" stroke-linecap="round"/>',
    '<g fill="currentColor" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">',
    gsub('<path d=', '<path fill="none" d=', silhouettes[labels], fixed = TRUE), '</g></svg>',
    '<span class="plant-type-label"><b style="background:', colours, '">', codes, '</b>',
    esc(labels), '</span></div>')), '</div>')
}

descriptor_mosaic <- function(z, label, crop, environments, featured = FALSE, anchor = "", number = "") {
  entries <- unique(z$entry_name)
  states <- sort(unique(z$state), method = "radix")
  palette <- c("#18675b", "#835128", "#624789", "#365b87", "#91394d", "#586224", "#635248", "#33464b")
  assert(length(states) <= length(palette), "Descriptor graphic requires additional distinct symbols.")
  codes <- LETTERS[seq_along(states)]
  colours <- palette[seq_along(states)]
  colour_descriptor <- z$question[1] %in% colour_descriptors
  swatches <- if (colour_descriptor) descriptor_hues(states) else as.list(colours)
  illustrated <- crop == "Spider plant" && z$question[1] == "plant_type"
  pitch <- 30L
  h <- 76 + pitch * length(entries)
  x <- 342 + 106 * (0:5)
  y <- 77 + pitch * (seq_along(entries) - 1L)
  sites <- environments$Site
  seasons <- environments$Season
  body <- lapply(seq_along(entries), function(i) {
    line <- z[z$entry_name == entries[i], ]
    cells <- lapply(seq_along(x), function(j) {
      batch <- line[line$season == seasons[j] & line$location == sites[j], ]
      batch <- batch[order(batch$block), ]
      index <- match(batch$state, states)
      split <- length(unique(index)) > 1L
      at <- x[j] + 5 + 30 * (0:2)
      paste0('<rect x="', x[j], '" y="', y[i] - 16, '" width="96" height="25" rx="4" fill="',
        if (split) '#ffefdc' else '#f2f6f3', '" stroke="', if (split) '#89511e' else 'none', '"/>',
        join(vapply(seq_along(index), function(k) {
          hues <- swatches[[index[k]]]
          width <- 26 / length(hues)
          paste0('<g><title>', esc(paste(entries[i], "· Season", seasons[j], "·", sites[j],
            "· Bed", batch$block[k], "·", batch$state[k])), '</title>',
            join(paste0('<rect x="', at[k] + width * (seq_along(hues) - 1L), '" y="', y[i] - 13,
              '" width="', width, '" height="19" rx="', if (length(hues) == 1L) 3 else 0,
              '" fill="', hues, '"', ifelse(hues == "#f8f8ed", ' stroke="#789087" stroke-width=".6"', ""), '/>')),
            '<text class="token', if (colour_descriptor) " colour-token" else "", '" x="',
            at[k] + 13, '" y="', y[i] + 1, '" text-anchor="middle">', codes[index[k]], '</text></g>')
        }, "")))
    })
    paste0('<text x="12" y="', y[i] + 1, '">', esc(entries[i]), '</text>', join(cells))
  })
  title <- paste(esc(public_crop(crop)), "·", esc(label), "by entry, site-season and field bed")
  if (featured) {
    anchor <- "vegetative-branching"
    number <- "4B"
  }
  if (illustrated) anchor <- "spider-plant-type"
  paste0('<figure class="descriptor-figure"',
    if (nzchar(anchor)) paste0(' id="', esc(anchor), '"') else "",
    '><figcaption><b>', if (nzchar(number)) paste0("Figure ", number, " · ") else "", title, '</b><br>',
    if (illustrated) paste("Each site-season group shows the three beds in block order.",
      "A border marks different responses among beds.",
      "The silhouettes illustrate the two recorded plant forms.") else paste(
      "The three symbols in each site-season cell represent beds in blocks 1, 2 and 3, from left to right.",
      "A border around the group marks different responses among those beds. Colours and letters identify responses for this descriptor."),
    if (colour_descriptor) paste(" Swatches represent the recorded colour names. Split swatches show colours",
      "selected together on one bed.",
      if ("Intermediate" %in% states) "A neutral swatch represents Intermediate." else "",
      if ("Mixture" %in% states) "A neutral swatch represents Mixture." else "") else "",
    '</figcaption>',
    if (illustrated) plant_type_legend(states, codes, colours) else
      descriptor_legend(states, codes, if (colour_descriptor) swatches else colours, colour_descriptor),
    '<p class="mobile-note note">Scroll horizontally to see all six site-seasons.</p>',
    '<div class="descriptor-plot" tabindex="0" aria-label="Scrollable descriptor chart">',
    '<svg viewBox="0 0 987 ', h, '" role="img" aria-label="', title,
    '. Exact counts and percentages are given in the frequency tables.">',
    '<text class="panel-label" x="12" y="46">Entry</text>',
    join(paste0('<text class="panel-label" text-anchor="middle" x="', x[c(1,3,5)] + 101,
      '" y="23">Season ', 1:3, '</text>')),
    join(paste0('<text class="axis" text-anchor="middle" x="', x + 48, '" y="46">', sites, '</text>')),
    join(body), '</svg></div></figure>')
}

vegetative_agreement_figure <- function(patterns, crops) {
  counts <- table(factor(patterns$crop, levels = crops), factor(patterns$pattern, levels = 1:3))
  ticks <- seq(0, ceiling(max(rowSums(counts)) / 10) * 10, by = 10)
  sx <- function(v) 192 + 697 * v / max(ticks)
  fill <- c("#226858", "url(#within-only)", "url(#within-different)")
  y <- 42 + 30 * (seq_along(crops) - 1L)
  bars <- lapply(seq_along(crops), function(i) {
    n <- as.integer(counts[i, ])
    starts <- c(0L, head(cumsum(n), -1L))
    keep <- n > 0L
    paste0('<text x="12" y="', y[i] + 4, '">', esc(public_crop(crops[i])), '</text>',
      join(paste0('<rect x="', sx(starts[keep]), '" y="', y[i] - 10, '" width="',
        sx(n[keep]) - sx(0), '" height="20" fill="', fill[keep], '"/>',
        '<text class="token" text-anchor="middle" x="', sx(starts[keep] + n[keep] / 2),
        '" y="', y[i] + 4, '">', n[keep], '</text>')),
      '<text class="axis" x="', sx(sum(n)) + 7, '" y="', y[i] + 4, '">', sum(n), '</text>')
  })
  paste0('<figure id="vegetative-agreement" class="descriptor-figure"><figcaption><b>',
    'Figure 4A · Agreement in vegetative descriptors within and across site-seasons</b><br>',
    'Each bar counts entry–descriptor pairs within a crop. Each pair represents 18 field beds, three in each of six site-seasons. ',
    'The number at the end of a bar is the total number of pairs evaluated for that crop.</figcaption>',
    '<div class="descriptor-legend agreement-key">',
    '<span><b style="background:#226858" aria-hidden="true"></b>Same response in all 18 beds</span>',
    '<span><b class="within-only" aria-hidden="true"></b>Beds agree within each site-season and differ between settings</span>',
    '<span><b class="within-different" aria-hidden="true"></b>Beds differ within at least one site-season</span></div>',
    '<p class="mobile-note note">Scroll horizontally to see the full scale.</p>',
    '<div class="descriptor-plot" tabindex="0" aria-label="Scrollable agreement chart">',
    '<svg viewBox="0 0 935 318" role="img" aria-label="Vegetative descriptor agreement by crop and entry–descriptor pair">',
    '<defs><pattern id="within-only" width="7" height="7" patternUnits="userSpaceOnUse">',
    '<rect width="7" height="7" fill="#68518d"/><path d="M-1 6L6 -1M3 9L10 2" stroke="#fff" opacity=".25"/></pattern>',
    '<pattern id="within-different" width="6" height="6" patternUnits="userSpaceOnUse">',
    '<rect width="6" height="6" fill="#a36130"/><circle cx="3" cy="3" r=".75" fill="#fff" opacity=".38"/></pattern></defs>',
    join(paste0('<line class="gridline" x1="', sx(ticks), '" x2="', sx(ticks), '" y1="23" y2="269"/>')),
    join(bars), join(paste0('<text class="axis" y="286" text-anchor="middle" x="', sx(ticks), '">', ticks, '</text>')),
    '<text class="axis" x="540" y="308" text-anchor="middle">Number of entry–descriptor pairs</text></svg></div></figure>')
}

descriptor_frequency <- function(z, label, crop, environments, options, id, mode) {
  entries <- unique(z$entry_name)
  offered <- lapply(1:3, function(s) options[[key(crop, z$question[1], s)]])
  same_options <- all(vapply(offered, setequal, TRUE, offered[[1]]))
  pooled <- mode != "sets" || same_options
  states <- if (mode == "sets") sort(unique(z$state)) else Reduce(union, offered)
  by_state <- if (mode == "sets") strsplit(states, " + ", fixed = TRUE) else as.list(states)
  eligibility <- matrix(vapply(offered, function(o) vapply(by_state, function(s) all(s %in% o), TRUE),
    logical(length(states))), nrow = length(states))
  grid <- expand.grid(`Response` = states, Entry = entries, stringsAsFactors = FALSE)
  grid <- grid[, c("Entry", "Response")]
  cells <- matrix(esc(as.matrix(grid)), nrow(grid))
  combined <- if (same_options) "All six<br>site-seasons" else "All eligible<br>beds"
  headings <- c(paste("Season", environments$Season, "·", environments$Site),
    if (pooled) "All eligible beds")
  for (j in seq_along(headings)) {
    sub <- if (j <= nrow(environments))
      z[z$season == environments$Season[j] & z$location == environments$Site[j], ] else z
    paired <- vapply(seq_len(nrow(grid)), function(i) {
      state <- match(grid$Response[i], states)
      rows <- which(sub$entry_name == grid$Entry[i] & eligibility[state, sub$season])
      response <- grid$Response[i]
      count <- if (mode == "sets") sum(sub$state[rows] == response) else
        sum(vapply(sub$selected[rows], function(values) response %in% values, TRUE))
      c(count, length(rows))
    }, numeric(2))
    counts <- paired[1, ]
    denom <- paired[2, ]
    fraction <- counts / pmax(denom, 1)
    grid[[headings[j]]] <- counts
    cells <- cbind(cells, ifelse(denom == 0, "Not offered", paste0('<span class="descriptor-frequency" style="--shade:',
      sprintf("%.3f", .03 + .35 * fraction), '"><b>', sub("\\.0%", "%", pct(fraction)),
      '</b><small>', counts, ' of ', denom, '</small></span>')))
  }
  type <- switch(mode, sets = "Complete colour combinations", multi = "Individual colour choices",
                 "Response frequencies")
  note <- paste("Each cell shows the percentage and count of answered beds for the entry in that column’s setting.",
    if (pooled && same_options) "The last column combines all six site-seasons.",
    "Darker shading indicates a higher share of beds.",
    switch(mode, sets = "A plus sign joins colours selected together on one bed. Each bed contributes one complete combination.",
      multi = "All offered colours are shown. A bed may contribute to more than one colour, so percentages across colours can exceed 100%.",
      "Each bed contributes one response. All offered choices are shown, including those recorded on zero beds."),
    if (!same_options) paste("Seasonal choice lists differ. Not offered marks an unavailable response.",
      if (pooled) "The combined denominator includes only beds where the option was offered." else
        "Complete combinations are shown by setting."))
  sub('<table ', '<table class="descriptor-frequencies" ',
    report_table(grid, paste(esc(public_crop(crop)), "·", esc(label), "·", type), id, cells, note,
      headings = c("Entry", "Response", paste0("Season ", environments$Season, "<br>", esc(environments$Site)),
        if (pooled) combined)), fixed = TRUE)
}

vegetative_signatures <- function(z, patterns, labels) {
  recurring <- patterns[patterns$pattern == 1L, ]
  recurring <- recurring[vapply(seq_len(nrow(recurring)), function(i) {
    domain <- z[z$species_group == recurring$crop[i] & z$question == recurring$question[i], ]
    entry <- recurring$entry[i]
    state <- unique(domain$state[domain$entry_name == entry])
    peers <- domain[domain$entry_name != entry, ]
    nrow(peers) > 0L && all(peers$state != state)
  }, TRUE), ]
  signatures <- do.call(rbind, lapply(seq_len(nrow(recurring)), function(i) {
    r <- recurring[i, ]
    domain <- z[z$species_group == r$crop & z$question == r$question, ]
    same <- domain$entry_name == r$entry
    data.frame(Crop = public_crop(r$crop), Entry = r$entry, Descriptor = unname(labels[r$question]),
      `Recorded response` = unique(domain$state[same]),
      `Beds of this entry with response` = paste(sum(same), "of", sum(same)),
      `Beds of other entries with response` = paste(0, "of", sum(!same)), check.names = FALSE)
  }))
  profiles <- lapply(split(z, z$species_group), function(crop) {
    by_bed <- split(crop, crop$bed_id)
    data.frame(entry = vapply(by_bed, function(y) y$entry_name[1], ""),
      profile = vapply(by_bed, function(y) join(paste0(y$state[order(y$question)], "\034")), ""))
  })
  unique_profiles <- lapply(profiles, function(y) {
    entries <- unique(y$entry)
    if (length(entries) < 2L) return(character())
    entries[vapply(entries, function(entry) {
      target <- unique(y$profile[y$entry == entry])
      length(target) == 1L && all(y$profile[y$entry != entry] != target)
    }, TRUE)]
  })
  unique_keys <- unlist(Map(function(crop, entries) {
    if (length(entries)) key(crop, entries) else character()
  }, names(unique_profiles), unique_profiles), use.names = FALSE)
  list(table = signatures, unique_profiles = length(unique_keys),
       also_single = sum(unique_keys %in% key(recurring$crop, recurring$entry)))
}

vegetative_section <- function(d, p, design) {
  veg <- field_descriptor_data(d, p, design, "vegetative")
  z <- veg$answers
  patterns <- vegetative_patterns(z)
  crops <- unique(design$entries$species_group)
  env <- site_calendar(design)
  branching <- z[z$species_group == "Amaranth" & z$question == "branching_index", ]
  coverage <- do.call(rbind, lapply(crops, function(crop) {
    y <- z[z$species_group == crop, ]
    data.frame(Crop = public_crop(crop), Entries = length(unique(y$entry_name)),
      `Field beds` = length(unique(y$bed_id)), `Descriptors recorded` = length(unique(y$question)),
      `Recorded answers` = nrow(y), check.names = FALSE)
  }))
  splits <- split(z, with(z, key(species_group, entry_name, question, season, location)))
  different <- Filter(function(y) length(unique(y$state)) > 1L, splits)
  assert(length(different) == sum(patterns$split_groups), "Vegetative disagreements do not reconcile.")
  exceptions <- do.call(rbind, lapply(different, function(y) {
    y <- y[order(y$block), ]
    data.frame(Crop = public_crop(y$species_group[1]), Entry = y$entry_name[1],
      Descriptor = unname(veg$labels[y$question[1]]), Season = y$season[1], Site = y$location[1],
      `Block 1 bed` = y$state[1], `Block 2 bed` = y$state[2], `Block 3 bed` = y$state[3],
      `Largest matching group` = paste(max(table(y$state)), "of", nrow(y)),
      check.names = FALSE)
  }))
  signatures <- vegetative_signatures(z, patterns, veg$labels)
  unique_by_domain <- vapply(split(z$state, key(z$species_group, z$question)),
    function(state) length(unique(state)), 0L)
  catalogue <- lapply(seq_along(crops), function(i) {
    crop <- crops[i]
    y <- z[z$species_group == crop, ]
    q <- intersect(names(veg$labels), unique(y$question))
    sections <- lapply(seq_along(q), function(j) {
      field <- q[j]
      w <- y[y$question == field, ]
      label <- veg$labels[[field]]
      id <- paste0(i, "-", j)
      is_multi <- field %in% veg$multi
      graphic <- if (field == "branching_index") {
        '<p class="note"><a href="#vegetative-branching">Figure 4B shows the branching pattern of all amaranth beds.</a></p>'
      } else descriptor_mosaic(w, label, crop, env)
      table <- descriptor_frequency(w, label, crop, env, veg$options,
        paste0("vegetative-options-", id), if (is_multi) "multi" else "single")
      sets <- if (is_multi) descriptor_frequency(w, label, crop, env, veg$options,
        paste0("vegetative-sets-", id), "sets") else ""
      disclosure(label, c(graphic, table, sets))
    })
    disclosure(paste(public_crop(crop), "·", length(unique(y$entry_name)),
      if (length(unique(y$entry_name)) == 1L) "entry" else "entries", "·", length(q), "descriptors"), sections)
  })
  paste0('<section id="vegetative"><span class="tag">04 · Vegetative identity</span>',
    '<h2>Which visible traits characterised the entries?</h2>',
    '<p class="lede">The study recorded ', fmt(nrow(z)), ' vegetative descriptor answers across ',
    fmt(length(unique(z$bed_id))), ' field beds and all ', fmt(nrow(design$entries)),
    ' entries. The questionnaires assigned descriptors by crop. Each reported frequency uses the beds with a recorded answer for that descriptor.</p>',
    report_table(coverage, "Table 5 · Vegetative descriptors and recorded answers by crop", "vegetative-coverage",
      note = "A recorded answer is one descriptor response on one bed. A response may contain several colour choices. Each entry has three beds in each of six site-seasons."),
    '<p>Across the eight crops, ', sum(unique_by_domain == 1L), ' of ', length(unique_by_domain),
    ' crop-specific descriptors had the same response on every bed of that crop. ',
    'For example, both African nightshade entries shared all four recorded descriptors across 36 beds. ',
    'Among spider plant entries, Tall broad leaves was Upright on all 18 of its beds, while the other two entries were recorded as Spread on all 36 of theirs. ',
    '<a href="#spider-plant-type">See the illustrated spider plant type key</a>.</p>',
    '<p class="note">The descriptor frequencies follow published crop-characterisation practice. Grouping by entry and site-season retains field replication. ',
    '<a href="https://doi.org/10.1155/2017/6460498">Ngomuo et al. (2017)</a> · ',
    '<a href="https://doi.org/10.1371/journal.pone.0328567">Siamey et al. (2025)</a>.</p>',
    '<h3>Agreement within and across site-seasons</h3>',
    '<p>One entry–descriptor pair represents a single question across an entry’s 18 beds. ',
    'The same response recurred on all 18 beds for ', sum(patterns$pattern == 1L), ' of ', nrow(patterns),
    ' pairs. In ', sum(patterns$pattern == 2L), ' pairs, the three beds agreed in every site-season but the response differed between settings. ',
    'The remaining ', sum(patterns$pattern == 3L), ' pairs had different responses among beds in at least one setting.</p>',
    vegetative_agreement_figure(patterns, crops),
    '<p>Amaranth branching illustrates why agreement across replicate beds and agreement across settings are separate. ',
    'The three beds agreed within all 78 entry-by-site-season groups, yet the response varied across settings for three entries. ',
    'The other ten entries retained the same branching response across all six settings.</p>',
    descriptor_mosaic(branching, veg$labels[["branching_index"]], "Amaranth", env, featured = TRUE),
    '<h3>Where responses differed among beds</h3>',
    '<p>All three beds agreed in ', fmt(length(splits) - nrow(exceptions)), ' of ', fmt(length(splits)),
    ' entry–descriptor–site-season groups. The four exceptions are shown below, including rare responses that a majority summary would hide.</p>',
    report_table(exceptions, "Table 5A · Vegetative responses that differed among beds in the same site-season",
      "vegetative-disagreements", note = paste("Each row covers one entry and one descriptor.",
        "Block columns show each bed’s response. The largest matching group counts the beds sharing the most common response.",
        "A plus sign joins colours selected together on one bed.")),
    '<p class="note" id="vegetative-reading-note">The differing bed response remains part of the entry profile. These bed-level descriptors show which beds differed within each setting.</p>',
    '<h3>Which recurring responses distinguished an entry?</h3>',
    '<p>Across the collection, ', nrow(signatures$table),
    ' descriptor responses recurred on all 18 beds of an entry and appeared only on that entry’s beds within its crop. ',
    signatures$unique_profiles, ' entries also had a complete profile that was identical across all their beds and unique within the evaluated crop. ',
    signatures$also_single, ' of those entries already had a distinctive single response. ',
    'Elanda’s Twining habit distinguished it even though its leaf or leaflet shape varied across settings.</p>',
    report_table(signatures$table, "Table 5B · Vegetative responses recorded on every bed of one entry only",
      "vegetative-signatures", note = paste("Comparisons use all evaluated beds in the same crop across six site-seasons.",
        "The response may be used to distinguish the listed entry within this collection.")),
    '<h3 id="vegetative-profiles">Full descriptor frequencies and bed profiles</h3>',
    '<p class="screen-note">Expand a crop and descriptor to see the response on each bed and the exact frequency of each offered choice by entry and site-season.</p>',
    '<p class="note print-note">The HTML catalogue includes every offered choice and its exact frequency by entry and site-season.</p>',
    '<p>For colour questions that allowed several selections, the tables report individual choices and complete combinations separately. ',
    'A plus sign separates colours recorded together. Greenish-purple is a single listed choice, whereas Green + Purple contains two choices.</p>',
    '<p>The questionnaires included conditional Other descriptions for growth habit and leaf or leaflet shape. The applicable beds used listed responses throughout, with zero Other descriptions.</p>',
    '<p class="mobile-note note">Scroll charts and wide tables horizontally to see all six site-seasons.</p>',
    join(catalogue), '</section>')
}

leaf_number <- function(x) formatC(x, digits = 2, format = "f")

leaf_data <- function(d, design) {
  s <- d$leaf_samples
  b <- d$leaf_summary
  ids <- match(s$bed_id, b$bed_id)
  assert(nrow(s) == 7020L && nrow(b) == nrow(design$beds) && !anyNA(ids) &&
           !anyDuplicated(s$sample_id) && !anyDuplicated(b$bed_id) &&
           setequal(b$bed_id, design$beds$bed_id) &&
           all(s$leaf_length_cm > 0 & s$leaf_width_cm > 0) &&
           all(tabulate(ids, nrow(b)) == 10L), "Leaf pairs do not match the frozen sampling design.")
  assert(all(with(s, key(entry_id, environment_id, block)) ==
               with(b[ids, ], key(entry_id, environment_id, block))), "Leaf pairs are linked to the wrong beds.")
  assert(isTRUE(all.equal(s$leaf_length_cm / s$leaf_width_cm, s$leaf_length_width_ratio)),
         "Leaf aspect ratios must use paired measurements.")
  measures <- c(Length = "leaf_length_cm", Breadth = "leaf_width_cm", `Length-to-breadth ratio` = "leaf_length_width_ratio")
  for (v in unname(measures)) {
    data <- split(s[[v]], factor(s$bed_id, levels = b$bed_id))
    calculated <- vapply(data, function(x) c(n_valid = length(x), mean = mean(x), median = median(x),
      sd = stats::sd(x), min = min(x), q1 = unname(stats::quantile(x, .25)),
      q3 = unname(stats::quantile(x, .75)), max = max(x), iqr = stats::IQR(x)), numeric(9))
    frozen <- as.matrix(b[paste0(v, "_", rownames(calculated))])
    assert(isTRUE(all.equal(unname(t(calculated)), unname(frozen))), paste("Leaf summary differs:", v))
  }
  list(samples = s, beds = b, measures = measures)
}

leaf_organ <- function(crop) {
  unname(c(`African Nightshade` = "Leaf blade", Amaranth = "Leaf", Cowpea = "Leaflet",
    Crotalaria = "Leaf", `Ethiopian kales` = "Leaf or blade", `Jute mallow` = "Leaf",
    Pumpkin = "Leaf", `Spider plant` = "Leaflet")[crop])
}

leaf_scales <- function(length, breadth) {
  make <- function(v) {
    p <- pretty(c(0, max(v) * 1.02), n = 4)
    p[p >= 0]
  }
  list(length = make(length), breadth = make(breadth))
}

leaf_marker <- function(x, y, colour, shape, title) {
  mark <- switch(shape, diamond = paste0('<path d="M', x, ' ', y - 3.6, 'L', x + 3.6, ' ', y,
    'L', x, ' ', y + 3.6, 'L', x - 3.6, ' ', y, 'Z"'),
    triangle = paste0('<path d="M', x, ' ', y - 4, 'L', x + 3.7, ' ', y + 2.8,
      'L', x - 3.7, ' ', y + 2.8, 'Z"'),
    paste0('<circle cx="', x, '" cy="', y, '" r="3.3"'))
  paste0('<g><title>', esc(title), '</title>', mark,
    ' fill="', colour, '" fill-opacity=".82" stroke="#263e33" stroke-width=".65"/></g>')
}

leaf_panel <- function(z, label, axes, organ, samples = FALSE, zoom = FALSE) {
  xvalue <- z[[if (samples) "leaf_length_cm" else "leaf_length_cm_mean"]]
  yvalue <- z[[if (samples) "leaf_width_cm" else "leaf_width_cm_mean"]]
  xmax <- max(axes$length)
  ymax <- max(axes$breadth)
  xmin <- min(axes$length)
  ymin <- min(axes$breadth)
  sx <- 211 / (xmax - xmin)
  sy <- 133 / (ymax - ymin)
  if (!zoom) sx <- sy <- min(sx, sy)
  start <- 44 + (211 - sx * (xmax - xmin)) / 2
  base <- 155
  x <- function(v) round(start + sx * (v - xmin), 3)
  y <- function(v) round(base - sy * (v - ymin), 3)
  palette <- c("#266f5f", "#c17a37", "#7560a0")
  group <- if (samples) z$block else z$season
  shape <- if (samples) c("circle", "diamond", "triangle")[z$block] else
    ifelse(z$location == "Essunza", "diamond", "circle")
  description <- if (samples)
    paste0("Block ", z$block, ", sample ", z$sample_position) else
    paste0("Season ", z$season, ", ", z$location, ", Block ", z$block)
  pts <- vapply(seq_len(nrow(z)), function(i) leaf_marker(x(xvalue[i]), y(yvalue[i]),
    palette[group[i]], shape[i],
    paste0(description[i], " · Length ", leaf_number(xvalue[i]), " cm · Breadth ", leaf_number(yvalue[i]), " cm")), "")
  diag <- min(xmax, ymax)
  noun <- if (samples) organ else paste("Bed mean", tolower(organ))
  paste0('<div class="leaf-panel"><h4>', esc(label), '</h4><svg viewBox="0 0 270 193" role="img" aria-label="',
    esc(paste(label, noun, "length and breadth in centimetres")), '">',
    join(paste0('<line class="gridline" x1="', x(axes$length), '" x2="', x(axes$length),
      '" y1="', y(ymax), '" y2="', base, '"/>')),
    join(paste0('<line class="gridline" x1="', x(xmin), '" x2="', x(xmax), '" y1="', y(axes$breadth),
      '" y2="', y(axes$breadth), '"/>')),
    if (!zoom) paste0('<path d="M', x(0), ' ', y(0), ' L', x(diag), ' ', y(diag),
      '" fill="none" class="arch-zero" data-reference="equal-dimensions"/>') else "",
    join(paste0('<text x="', x(axes$length), '" y="169" text-anchor="middle">', axes$length, '</text>')),
    join(paste0('<text x="', x(xmin) - 5, '" y="', y(axes$breadth) + 4,
      '" text-anchor="end">', axes$breadth, '</text>')),
    join(pts), '<text x="', x(mean(c(xmin, xmax))), '" y="187" text-anchor="middle">Length (cm)</text>',
    '<text x="12" y="85" text-anchor="middle" transform="rotate(-90 12 85)">Breadth (cm)</text></svg></div>')
}

leaf_profile_figure <- function(b, crop, featured = FALSE) {
  organ <- leaf_organ(crop)
  axes <- leaf_scales(b$leaf_length_cm_mean, b$leaf_width_cm_mean)
  panels <- lapply(split(b, b$entry_name), function(z) leaf_panel(z, z$entry_name[1], axes, organ))
  paste0('<figure class="leaf-figure"', if (featured) ' id="cowpea-leaf-geometry"' else "", '>',
    '<figcaption><b>', if (featured) 'Figure 5A · ' else "", esc(public_crop(crop)), ' · Paired ',
    esc(tolower(organ)), ' dimensions by entry and field bed</b><br>',
    'Each point represents the mean length and breadth of ten paired measurements on one bed. ',
    'Each entry has 18 beds. Panels share the same scales within this crop. ',
    reference_line_key("Equal length and breadth (1:1)."),
    ' The line uses equal centimetre values on both axes. Points above it are broader than long.</figcaption>',
    '<div class="leaf-key"><span><b style="color:#266f5f">●</b> Season 1</span>',
    '<span><b style="color:#a8601e">●</b> Season 2</span><span><b style="color:#7560a0">●</b> Season 3</span>',
    '<span>Circle · Emmaloba</span><span>Diamond · Essunza</span></div><div class="leaf-panels">',
    join(panels), '</div></figure>')
}

leaf_partition <- function(s, measures) {
  do.call(rbind, lapply(names(measures), function(label) {
    v <- s[[measures[[label]]]]
    bed <- ave(v, s$bed_id)
    environment <- ave(v, s$entry_id, s$environment_id)
    entry <- ave(v, s$entry_id)
    square <- cbind((v - bed)^2, (bed - environment)^2, (environment - entry)^2)
    z <- rowsum(square, s$species_group)
    total <- rowsum((v - entry)^2, s$species_group)
    assert(isTRUE(all.equal(unname(rowSums(z)), as.vector(total))), "Leaf dispersion partition does not reconcile.")
    z <- z / as.vector(total)
    data.frame(crop = rownames(z), trait = label, organs = z[, 1], beds = z[, 2], settings = z[, 3],
      row.names = NULL)
  }))
}

leaf_partition_figure <- function(parts, crops) {
  fills <- c("#226858", "#68518d", "#a36130")
  panels <- lapply(unique(parts$trait), function(trait) {
    z <- parts[parts$trait == trait, ]
    z <- z[match(crops, z$crop), ]
    y <- 50 + 24 * (0:7)
    sx <- function(x) 122 + 182 * x
    bars <- vapply(seq_len(nrow(z)), function(i) {
      n <- unlist(z[i, c("organs", "beds", "settings")], use.names = FALSE)
      starts <- c(0, head(cumsum(n), -1))
      paste0('<text x="9" y="', y[i] + 3, '">', esc(public_crop(z$crop[i])), '</text>',
        join(paste0('<rect x="', sx(starts), '" y="', y[i] - 8, '" width="', 182 * n,
          '" height="15" fill="', fills, '"><title>', esc(z$crop[i]), ' · ',
          c("Within beds", "Between beds in one setting", "Between site-seasons"), ' · ', pct(n),
          '</title></rect>')))
    }, "")
    paste0('<svg viewBox="0 0 323 252" role="img" aria-label="', esc(trait), ' variation by crop and sampling level">',
      '<text x="9" y="21" style="font-weight:750">', esc(trait), '</text>', join(bars),
      join(paste0('<text x="', sx(c(0, .5, 1)), '" y="244" text-anchor="middle">', c("0%", "50%", "100%"), '</text>')),
      '</svg>')
  })
  paste0('<figure class="leaf-figure" id="leaf-dispersion"><figcaption><b>',
    'Figure 5C · Where paired leaf dimensions varied within entries</b><br>',
    'Each bar divides the total observed within-entry variation for one crop and trait. ',
    'The shares use squared differences from bed, site-season and entry means. Entry-to-entry differences are outside this partition.</figcaption>',
    descriptor_legend(c("Among sampled organs within beds", "Among beds within site-seasons",
      "Among site-seasons"), rep("&nbsp;", 3), fills),
    '<div class="leaf-partition">', join(panels), '</div></figure>')
}

leaf_entry_tables <- function(b, entry, crop, measures, index) {
  b <- b[order(b$season, b$location, b$block), ]
  site <- split(b, key(b$season, b$location))
  env <- do.call(rbind, lapply(site, function(z) {
    data.frame(Season = z$season[1], Site = z$location[1], Beds = nrow(z),
      `Median bed mean length (cm)` = leaf_number(median(z$leaf_length_cm_mean)),
      `Median bed mean breadth (cm)` = leaf_number(median(z$leaf_width_cm_mean)),
      `Median bed mean length-to-breadth ratio` = leaf_number(median(z$leaf_length_width_ratio_mean)),
      check.names = FALSE)
  }))
  prefix <- paste0(esc(entry), " (", esc(public_crop(crop)), ")")
  stats <- lapply(seq_along(measures), function(i) {
    v <- unname(measures[i])
    label <- names(measures)[i]
    suffix <- if (i <= 2L) " (cm)" else " (unitless)"
    labels <- c("Mean", "Median", "Sample SD", "Minimum", "First quartile", "Third quartile", "Maximum", "Interquartile range")
    z <- b[paste0(v, "_", c("mean", "median", "sd", "min", "q1", "q3", "max", "iqr"))]
    z[] <- lapply(z, leaf_number)
    names(z) <- labels
    z <- cbind(data.frame(Season = b$season, Site = b$location, Block = b$block,
      `Paired samples` = b[[paste0(v, "_n_valid")]], check.names = FALSE), z)
    disclosure(paste(label, "· Statistics by bed"), sub('<table ', '<table class="leaf-data-table" ',
      report_table(z, paste(prefix, "·", esc(paste0(label, suffix)), "by bed"), paste0("leaf-bed-", index, "-", i),
        note = paste("Each row summarises the paired samples from one bed. The interquartile range is the third quartile minus the first.",
          if (i == 3L) "Each ratio divides length by breadth on the same sampled organ." else "")), fixed = TRUE))
  })
  c(report_table(env, paste(prefix, "· Geometry by site-season"), paste0("leaf-setting-", index),
    note = paste("Each cell summarises three equally weighted bed means.",
      "The bed mean ratio is the average of the individual length-to-breadth ratios.")), stats)
}

leaf_geometry_section <- function(d, design) {
  data <- leaf_data(d, design)
  s <- data$samples
  b <- data$beds
  crops <- unique(design$entries$species_group)
  e <- design$entries
  parts <- leaf_partition(s, data$measures)
  overview <- do.call(rbind, lapply(crops, function(crop) {
    x <- b[b$species_group == crop, ]
    data.frame(Crop = public_crop(crop), `Sampled organ` = leaf_organ(crop), Entries = length(unique(x$entry_id)),
      Beds = nrow(x), `Paired samples` = fmt(sum(x$leaf_length_cm_n_valid)),
      `Median bed mean length (cm)` = leaf_number(median(x$leaf_length_cm_mean)),
      `Median bed mean breadth (cm)` = leaf_number(median(x$leaf_width_cm_mean)),
      `Median bed mean length-to-breadth ratio` = leaf_number(median(x$leaf_length_width_ratio_mean)),
      check.names = FALSE)
  }))
  atlas <- lapply(seq_along(crops), function(i) {
    crop <- crops[i]
    x <- b[b$species_group == crop, ]
    indices <- which(e$species_group == crop)
    summary <- do.call(rbind, lapply(indices, function(j) {
      entry <- e$entry_name[j]
      z <- x[x$entry_id == e$entry_id[j], ]
      do.call(rbind, lapply(seq_along(data$measures), function(k) {
        v <- unname(data$measures[k])
        means <- z[[paste0(v, "_mean")]]
        data.frame(Entry = entry, Metric = paste0(names(data$measures)[k], if (k <= 2L) " (cm)" else ""),
          Beds = nrow(z), `Paired samples` = sum(z[[paste0(v, "_n_valid")]]),
          `Smallest bed mean` = leaf_number(min(means)), `Median bed mean` = leaf_number(median(means)),
          `Largest bed mean` = leaf_number(max(means)),
          `Median within-bed interquartile range` = leaf_number(median(z[[paste0(v, "_iqr")]])),
          check.names = FALSE)
      }))
    }))
    detail <- lapply(indices, function(j) {
      entry <- e$entry_name[j]
      disclosure(paste(entry, "· Site-season and bed statistics"),
        leaf_entry_tables(x[x$entry_id == e$entry_id[j], ], entry, crop, data$measures, j))
    })
    plot <- if (crop == "Cowpea") '<p class="note"><a href="#cowpea-leaf-geometry">Figure 5A shows the cowpea bed means.</a></p>'
      else leaf_profile_figure(x, crop)
    disclosure(paste(public_crop(crop), "·", length(indices), if (length(indices) == 1L) "entry" else "entries"),
      c(plot, report_table(summary, paste(esc(public_crop(crop)), "· Distribution of bed means and within-bed spread by entry"),
        paste0("leaf-entry-summary-", i), note = paste("Every bed contributes one mean per metric.",
          "The last column is the median of the 18 within-bed interquartile ranges.",
          "Ratios use length and breadth measured on the same organ.")), detail))
  })
  cowpea <- b[b$species_group == "Cowpea", ]
  sword <- cowpea[cowpea$entry_name == "Sword-like leaves", ]
  other_cowpea <- cowpea[cowpea$entry_name != "Sword-like leaves", ]
  kale <- s[s$species_group == "Ethiopian kales", ]
  season_two <- kale[kale$season == 2L, ]
  narrow <- kale$season == 2L & kale$location == "Emmaloba"
  out <- leaf_partition(kale[!narrow, ], data$measures)
  ratio_label <- "Length-to-breadth ratio"
  kale_ratio <- parts$settings[parts$crop == "Ethiopian kales" & parts$trait == ratio_label]
  inset_axes <- leaf_scales(season_two$leaf_length_cm, season_two$leaf_width_cm)
  zoom_axes <- list(length = pretty(kale$leaf_length_cm[narrow], n = 4),
                    breadth = pretty(kale$leaf_width_cm[narrow], n = 4))
  partition_table <- data.frame(Crop = public_crop(parts$crop), Metric = parts$trait,
    `Among organs within beds` = pct(parts$organs), `Among beds within site-seasons` = pct(parts$beds),
    `Among site-seasons within entries` = pct(parts$settings), check.names = FALSE)
  paste0('<section id="leaf-geometry"><span class="tag">05 · Leaf geometry and within-bed diversity</span>',
    '<h2>How did sampled leaf dimensions and shape vary?</h2>',
    '<p class="lede">The study recorded ', fmt(nrow(s)), ' paired lengths and breadths from ',
    fmt(nrow(b)), ' field beds. Each bed contributed ten leaves, leaflets or blades, according to the crop. ',
    'Bed means give each field bed equal weight in the summaries.</p>',
    '<div class="leaf-measurement"><svg viewBox="0 0 96 80" aria-hidden="true">',
    '<path d="M46 69C34 62 23 53 20 42C22 31 35 20 46 9C58 20 71 31 72 42C69 54 57 63 46 69Z" fill="#d8eadd" stroke="#32644e" stroke-width="1.5"/>',
    '<path d="M46 12V66M21 42H71M43 16L46 12L49 16M43 62L46 66L49 62M25 39L21 42L25 45M67 39L71 42L67 45" fill="none" stroke="#234e40" stroke-width="1.5"/>',
    '<text x="52" y="29" font-size="12" fill="#183f34">L</text><text x="77" y="46" font-size="12" fill="#183f34">B</text></svg>',
    '<p><b>Paired length (L) and breadth (B).</b> The schematic shows the two dimensions on the same sampled organ. ',
    'The length-to-breadth ratio divides those paired measurements before averaging the ratios for a bed.</p></div>',
    '<p>The questionnaire specifies the sixth or eighth leaf for amaranth and sampling at 50% flowering for jute mallow. ',
    'Cowpea and spider plant measurements refer to leaflets. African nightshade measurements refer to blades. ',
    'The Ethiopian kales questionnaire uses both leaf and blade wording for the paired measurements.</p>',
    report_table(overview, "Table 6 · Leaf geometry and sampling support by crop", "leaf-overview",
      note = paste("Each median summarises bed means within the crop. Length and breadth are in centimetres.",
        "Length-to-breadth ratios are unitless and use paired measurements from the same sampled organ.",
        "The sampled organ and protocol vary by crop.")),
    '<h3>Paired dimensions reveal a distinctive cowpea shape</h3>',
    '<p>Sword-like leaves had the narrowest bed means across the cowpea collection. Its greatest bed mean breadth was ',
    leaf_number(max(sword$leaf_width_cm_mean)), ' cm. The smallest bed mean breadth among the other three entries was ',
    leaf_number(min(other_cowpea$leaf_width_cm_mean)), ' cm. Their bed mean lengths overlapped. ',
    'The paired dimensions distinguish an entry that length alone would leave within the range of the other cowpeas. ',
    'This complements its recurring <a href="#vegetative-signatures">Lineate descriptor in C04</a>.</p>',
    leaf_profile_figure(cowpea, "Cowpea", featured = TRUE),
    '<h3>How much of the shape contrast came from one setting?</h3>',
    '<p>The single Ethiopian kales entry had 30 leaf or blade breadths between ',
    leaf_number(min(kale$leaf_width_cm[narrow])), ' and ', leaf_number(max(kale$leaf_width_cm[narrow])),
    ' cm at Emmaloba in Season 2. All three beds showed the pattern. At Essunza in the same season, the 30 breadths ranged from ',
    leaf_number(min(season_two$leaf_width_cm[season_two$location == "Essunza"])), ' to ',
    leaf_number(max(season_two$leaf_width_cm[season_two$location == "Essunza"])),
    ' cm.</p>',
    '<figure class="leaf-figure" id="kale-leaf-inset"><figcaption><b>Figure 5B · Ethiopian kales leaf or blade dimensions within beds in Season 2</b><br>',
    'Each mark is one paired measurement. Each site panel contains ten samples from each of three beds. ',
    'Colours and symbols distinguish the beds within each site. Panels share the same axes. ',
    reference_line_key("Equal length and breadth (1:1)."),
    ' Points above it are broader than long.</figcaption>',
    '<div class="leaf-key"><span><b style="color:#266f5f">●</b> Block 1 bed</span>',
    '<span><b style="color:#a8601e">◆</b> Block 2 bed</span><span><b style="color:#7560a0">▲</b> Block 3 bed</span></div>',
    '<div class="leaf-panels leaf-paired">',
    join(lapply(split(season_two, season_two$location), function(z)
      leaf_panel(z, z$location[1], inset_axes, "Leaf or blade", samples = TRUE))),
    '</div>',
    disclosure("Zoom into the 30 Emmaloba measurements",
      c('<p class="note">This inset shows the same Emmaloba samples on narrower axes. Equal length and breadth falls outside these axis ranges. Overlapping marks share measured dimensions.</p>',
        leaf_panel(kale[narrow, ], "Emmaloba · Season 2 detail", zoom_axes, "Leaf or blade", samples = TRUE, zoom = TRUE))),
    '</figure>',
    '<aside class="rule-note" id="kale-breadth-note"><p><b>Reading the unusually narrow breadths.</b> The 30 Emmaloba breadths match the source records, and the Season 2 questionnaire specifies centimetres. The reason for the pattern remains open. ',
    'With all six settings included, differences between site-seasons accounted for ', pct(kale_ratio),
    ' of the observed within-entry variation in kale length-to-breadth ratios. Repeating the calculation with the other five settings gave ',
    pct(out$settings[out$trait == ratio_label]), '. The full results retain all six settings. ',
    'The comparison shows how strongly the partition depends on the three Emmaloba beds in Season 2.</p></aside>',
    '<p class="note">The leaf summaries use the ten retained pairs per bed. See the <a href="#extra-leaf-record">reconciliation of the extra Mtere leaf record</a>.</p>',
    '<h3>Where did variation occur within entries?</h3>',
    '<p>For length-to-breadth ratio, differences among sampled organs within the same bed accounted for more than half of observed within-entry variation in ',
    sum(parts$trait == ratio_label & parts$organs > .5), ' of the eight crops. ',
    'In pumpkin, that share was ', pct(parts$organs[parts$trait == ratio_label & parts$crop == "Pumpkin"]),
    ', compared with ', pct(parts$settings[parts$trait == ratio_label & parts$crop == "Pumpkin"]),
    ' among site-seasons. A bed mean describes the centre of its ten observations. The within-bed spread shows how far individual measurements vary around that centre.</p>',
    leaf_partition_figure(parts, crops),
    '<details class="leaf-partition-values" open><summary>Exact shares of within-entry variation</summary>',
    report_table(partition_table, "Table 6A · Percentage of observed within-entry variation by sampling level",
        "leaf-partition-table", note = paste("The three shares for each crop and metric sum to 100% before rounding.",
          "The denominator is the sum of squared deviations of paired measurements from their entry mean.",
          "The table pools squared deviations across the entries within each crop.")), '</details>',
    '<h3 id="leaf-profiles">Geometry profiles for all 39 entries</h3>',
    '<p class="screen-note">Expand a crop for its entry-faceted length–breadth plot and summary. Open an entry to see medians by site-season and the exact distribution statistics for each bed.</p>',
    '<p class="note print-note">The HTML catalogue includes the entry plots and exact bed statistics for all eight crops.</p>',
    '<p class="mobile-note note">Scroll wide tables horizontally to see all columns.</p>', join(atlas),
    '<p class="note">Paired dimensions and within-entry ranges follow published characterisation practice. ',
    'The catalogue adds the separation of within-bed spread from differences among beds and site-seasons. ',
    '<a href="https://doi.org/10.1155/2017/6460498">Ngomuo et al. (2017)</a>.</p></section>')
}

timing_data <- function(d, design) {
  b <- design$beds
  events <- c("date_first_flower", "date_50_flowering", "fruiting_date", "maturity_date",
              "first_harvest_date", "last_harvest_date")
  labels <- setNames(c("First flower emergence", "50% flowering", "50% of plants with pods, siliques or fruits",
    "Colour-change maturity", "First harvest", "Last harvest"), events)
  intervals <- list(
    first_to_50_flowering_days = c(1, 2), flowering50_to_fruiting50_days = c(2, 3),
    fruiting50_to_maturity_days = c(3, 4), first_flower_to_maturity_days = c(1, 4),
    first_flower_to_first_harvest_days = c(1, 5), maturity_to_first_harvest_days = c(4, 5),
    recorded_harvest_span_days = c(5, 6))
  origin <- design$batches
  i <- match(b$batch_id, origin$batch_id)
  b$sowing_date <- origin$sowing_date[i]
  assert(!anyNA(b$sowing_date) &&
           all(with(b, key(entry_id, season, location)) == with(origin[i, ], key(entry_id, season, location))),
         "Flowering dates are linked to the wrong sowing batch.")
  statuses <- d$field_question_status
  for (event in events) {
    rows <- statuses[statuses$question == event, ]
    status <- rows$status[match(b$bed_id, rows$bed_id)]
    assert(!anyNA(status) && all((status == "observed_valid") == !is.na(b[[event]])),
           paste("Date availability differs from seasonal form:", event))
    assert(identical(as.integer(b[[event]] - b$sowing_date), b[[paste0(event, "_das")]]),
           paste("Days after sowing differ for:", event))
  }
  for (n in names(intervals)) {
    q <- events[intervals[[n]]]
    assert(identical(as.integer(b[[q[2]]] - b[[q[1]]]), b[[n]]),
           paste("Paired developmental interval differs:", n))
  }
  list(beds = b, events = events, labels = labels, intervals = intervals)
}

timing_labels <- function(timing, crop) {
  labels <- timing$labels
  if (crop == "Pumpkin") {
    labels[1] <- "First female flower emergence"
    labels[5] <- "First commercial-stage harvest"
  }
  labels
}

timing_date <- function(x) format(x, "%d %b %Y")
timing_stat <- function(x, unavailable) {
  z <- x[!is.na(x)]
  if (!length(z)) return(unavailable)
  paste0('<span class="timing-value"><b>', format(median(z), trim = TRUE, drop0trailing = TRUE),
    '</b><small>Min ', min(z), ' · Max ', max(z), '</small><small>', length(z), ' beds</small></span>')
}

timing_tables <- function(z, timing, id) {
  z <- z[order(z$season, z$location, z$block), ]
  crop <- z$species_group[1]
  entry <- z$entry_name[1]
  prefix <- paste0(esc(entry), " (", esc(public_crop(crop)), ")")
  labs <- timing_labels(timing, crop)
  das <- paste0(timing$events, "_das")
  eligible <- vapply(das, function(n) any(!is.na(z[[n]])), TRUE)
  intervals <- names(timing$intervals)
  interval_labels <- vapply(timing$intervals, function(i) paste(labs[i], collapse = " to "), "")
  names(interval_labels)[7] <- names(timing$intervals)[7]
  interval_labels[7] <- "Recorded harvest span"
  duration <- vapply(intervals, function(n) any(!is.na(z[[n]])), TRUE)
  settings <- split(z, key(z$season, z$location))
  summaries <- function(metrics, labels, name, suffix, note, unavailable) {
    table <- data.frame(Season = vapply(settings, function(y) y$season[1], 1L),
      Site = vapply(settings, function(y) y$location[1], ""), check.names = FALSE)
    for (i in seq_along(metrics)) table[[labels[i]]] <- vapply(settings, function(y)
      timing_stat(y[[metrics[i]]], unavailable), "")
    cells <- as.matrix(table)
    cells[, 1:2] <- esc(cells[, 1:2])
    sub('<table ', '<table class="timing-table" ',
      report_table(table, paste(prefix, "·", name), paste0("timing-", suffix, "-", id), cells, note),
      fixed = TRUE)
  }
  date_table <- data.frame(Season = z$season, Site = z$location, Block = z$block,
    `Sowing date` = timing_date(z$sowing_date), check.names = FALSE)
  for (j in which(eligible)) date_table[[labs[j]]] <- ifelse(is.na(z[[das[j]]]), "Not requested",
    paste0(timing_date(z[[timing$events[j]]]), " · Day ", z[[das[j]]]))
  bed_intervals <- date_table[, c("Season", "Site", "Block")]
  for (j in which(duration)) bed_intervals[[interval_labels[j]]] <- ifelse(is.na(z[[intervals[j]]]),
    "50% flowering date not requested", z[[intervals[j]]])
  pumpkin_note <- if (crop == "Pumpkin") "The Season 1 questionnaire did not request a 50% flowering date for pumpkin." else ""
  c(summaries(das[eligible], labs[eligible], "Developmental events by site-season", "events",
      trimws(paste("Values are days after sowing. Each cell shows the median, minimum, maximum and contributing beds.", pumpkin_note)),
      "Not requested"),
    summaries(intervals[duration], interval_labels[duration], "Intervals between recorded events by site-season", "intervals",
      "Values are days between two recorded events on the same bed. Each cell shows the median, minimum, maximum and contributing beds. A negative maturity-to-harvest value indicates harvest before colour-change maturity.",
      "50% flowering date not requested"),
    disclosure("Sowing and event dates by bed", sub('<table ', '<table class="timing-table" ',
      report_table(date_table, paste(prefix, "· Sowing and observed event dates"), paste0("timing-bed-", id),
        note = trimws(paste("Each event cell shows its recorded calendar date and day after sowing. Day 0 is the matching nursery batch’s sowing date.", pumpkin_note))),
      fixed = TRUE)),
    disclosure("Exact intervals by bed", sub('<table ', '<table class="timing-table" ',
      report_table(bed_intervals, paste(prefix, "· Intervals between observed events"), paste0("timing-bed-interval-", id),
        note = "Each duration equals the second named event date minus the first, in days. A negative maturity-to-harvest value indicates harvest before colour-change maturity."),
      fixed = TRUE)))
}

timing_plot <- function(content, width, height, label) {
  paste0('<p class="mobile-note note">Scroll horizontally to see the full scale.</p>',
    '<div class="timing-plot" tabindex="0" aria-label="Scrollable developmental timing chart">',
    '<svg viewBox="0 0 ', width, ' ', height, '" role="img" aria-label="', esc(label), '">',
    content, '</svg></div>')
}

timing_calendar <- function(z, timing, environments, horizon, featured = FALSE) {
  labels <- timing_labels(timing, z$species_group[1])
  variables <- paste0(timing$events, "_das")
  active <- vapply(variables, function(v) any(!is.na(z[[v]])), TRUE)
  colours <- c("#265e53", "#3e778b", "#7b6531", "#764f89", "#a45d3d", "#465a6b")
  codes <- c("F1", "F50", "P50", "M", "H1", "HL")
  # Lanes are a display device so close dates stay legible within a setting.
  row_height <- 20 + 12 * sum(active)
  bottom <- 25 + row_height * 6
  sx <- function(v) 218 + 620 * pmin(v, horizon) / horizon
  ticks <- pretty(c(0, horizon), n = 6)
  ticks <- ticks[ticks >= 0 & ticks <= horizon]
  groups <- vapply(seq_len(nrow(environments)), function(i) {
    season <- environments$Season[i]
    site <- environments$Site[i]
    b <- z[z$season == season & z$location == site, ]
    b <- b[order(b$block), ]
    top <- 22 + row_height * (i - 1)
    lanes <- vapply(seq_along(which(active)), function(k) {
      j <- which(active)[k]
      y <- top + 12 * k
      days <- b[[variables[j]]]
      code <- paste0('<text class="axis" text-anchor="end" x="208" y="', y + 4, '">', codes[j], '</text>')
      if (all(is.na(days))) return(paste0(code, '<text class="axis" x="', sx(0) + 5,
        '" y="', y + 4, '">', esc(labels[j]), ' date not requested</text>'))
      visible <- days[!is.na(days) & days <= horizon]
      mark <- vapply(seq_along(days), function(m) {
        if (is.na(days[m])) return("")
        tip <- paste("Season", season, "·", site, "· Block", b$block[m], "·",
                     labels[j], "· Day", days[m])
        if (days[m] > horizon) return(paste0('<g><title>', esc(tip), '</title><text x="', sx(horizon) + 6,
          '" y="', y + 4, '">→ Day ', days[m], '</text></g>'))
        paste0('<g><title>', esc(tip), '</title><circle cx="', sx(days[m]), '" cy="', y + (m - 2) * 2.5,
          '" r="3.3" fill="', colours[j], '" stroke="#fff" stroke-width=".5"/></g>')
      }, "")
      paste0(code, if (length(visible)) paste0('<line x1="', sx(min(visible)), '" x2="', sx(max(visible)),
        '" y1="', y, '" y2="', y, '" stroke="', colours[j], '" stroke-width="2"/>') else "",
        join(mark))
    }, "")
    paste0('<line class="rowline" x1="10" x2="951" y1="', top, '" y2="', top, '"/>',
      '<text x="12" y="', top + row_height / 2, '">Season ', season, ' · ', esc(site), '</text>', join(lanes))
  }, "")
  title <- paste0(z$entry_name[1], " (", public_crop(z$species_group[1]), ") · Developmental calendar by bed")
  axis <- paste0(join(paste0('<line class="gridline" x1="', sx(ticks), '" x2="', sx(ticks),
    '" y1="22" y2="', bottom, '"/>')), join(groups),
    join(paste0('<text class="axis" x="', sx(ticks), '" y="', bottom + 15,
      '" text-anchor="middle">', ticks, '</text>')),
    '<text class="axis" x="528" y="', bottom + 33, '" text-anchor="middle">Days after sowing</text>')
  paste0('<figure class="timing-figure"', if (featured) ' id="pumpkin-timing-calendar"' else "",
    '><figcaption><b>', if (featured) 'Figure 6B · ' else "", esc(title), '</b><br>',
    'Each dot represents one bed. The coloured segment runs from the earliest to the latest plotted bed date for that event in the site and season. ',
    'Labels and colours identify events in separate lanes.',
    if (z$species_group[1] == "Cowpea") " Cowpea panels use a shared scale through Day 120. The arrow gives the separately labelled date beyond that scale." else "",
    '</figcaption><div class="timing-legend">',
    join(paste0('<span><b style="color:', colours[active], '">', codes[active], '</b> · ', esc(labels[active]), '</span>')),
    '</div>', timing_plot(axis, 955, bottom + 43, title), '</figure>')
}

flowering_site_timing <- function(b, crop, featured = FALSE) {
  z <- b[b$species_group == crop, ]
  a <- stats::aggregate(date_first_flower_das ~ entry_name + season + location, z, median)
  a <- reshape(a, idvar = c("entry_name", "season"), timevar = "location", direction = "wide")
  a$difference <- a$date_first_flower_das.Emmaloba - a$date_first_flower_das.Essunza
  entries <- sort(unique(a$entry_name))
  limit <- max(10, ceiling(max(abs(a$difference)) / 10) * 10)
  y <- 67 + 24 * (seq_along(entries) - 1)
  plots <- vapply(1:3, function(s) {
    sx <- function(x) 315 + 213 * (s - 1) + 174 * (x + limit) / (2 * limit)
    w <- a[a$season == s, ]
    w <- w[match(entries, w$entry_name), ]
    ticks <- c(-limit, 0, limit)
    paste0('<text x="', sx(0), '" y="24" text-anchor="middle" style="font-weight:750">Season ', s, '</text>',
      '<line x1="', sx(0), '" x2="', sx(0), '" y1="41" y2="', max(y) + 13, '" stroke="#7e9187" stroke-dasharray="3 3"/>',
      join(paste0('<line class="rowline" x1="', sx(-limit), '" x2="', sx(limit),
        '" y1="', y, '" y2="', y, '"/>')),
      join(paste0('<g><title>', esc(paste(entries, "· Season", s, "· Difference", w$difference, "days")),
        '</title><circle cx="', sx(w$difference), '" cy="', y, '" r="4.7" fill="',
        ifelse(w$difference < 0, "#226858", "#a36234"), '"/></g>')),
      join(paste0('<text class="axis" x="', sx(ticks), '" y="', max(y) + 30, '" text-anchor="middle">', ticks, '</text>')))
  }, "")
  table <- data.frame(Entry = entries, check.names = FALSE)
  for (s in 1:3) {
    w <- a[a$season == s, ]
    table[[paste("Season", s)]] <- w$difference[match(entries, w$entry_name)]
  }
  caption <- paste("Each mark is the Emmaloba median minus the Essunza median for the same entry and season.",
    "Each site median uses three beds. Negative values indicate earlier flowering at Emmaloba.",
    "Positive values indicate earlier flowering at Essunza.")
  event <- if (crop == "Pumpkin") "first female flowering" else "first flowering"
  title <- paste0(public_crop(crop), " · Site differences in ", event)
  figure <- paste0('<figure class="timing-figure"', if (featured) ' id="amaranth-flowering-shifts"' else "",
    '><figcaption><b>', if (featured) 'Figure 6A · Amaranth first flowering shifted between the two sites' else esc(title),
    '</b><br>', caption, ' ', reference_line_key("Zero days of difference between the two site medians."), '</figcaption>',
    timing_plot(paste0(join(paste0('<text x="12" y="', y + 4, '">', esc(entries), '</text>')), join(plots),
      '<text class="axis" x="616" y="', max(y) + 48, '" text-anchor="middle">Emmaloba minus Essunza (days)</text>'),
      940, max(y) + 57, title), '</figure>')
  exact <- data.frame(Entry = a$entry_name, Season = a$season,
    "Emmaloba (days after sowing)" = a$date_first_flower_das.Emmaloba,
    "Essunza (days after sowing)" = a$date_first_flower_das.Essunza,
    "Emmaloba minus Essunza (days)" = a$difference, check.names = FALSE)
  exact <- exact[order(exact$Entry, exact$Season), ]
  values <- report_table(exact, esc(paste(public_crop(crop), "· Median days to", event, "by site and season")),
    note = caption)
  if (featured) figure <- paste0(figure, disclosure("Exact amaranth site differences", c(
    report_table(table, "Amaranth · Difference in median first flowering time between sites",
      "amaranth-flowering-differences", note = caption), values)))
  list(figure = if (featured) figure else c(figure, values), differences = table)
}

stalk_section <- function(d, design) {
  z <- d$stalk_summary
  s <- d$stalk_samples
  direct <- z$season == 1L
  assert(nrow(z) == 252L && nrow(s) == 1680L &&
           all(z$measurement_basis[direct] == "direct_S1_aggregate") &&
           all(z$measurement_basis[!direct] == "repeated_samples") &&
           all(is.na(z$stalk_length_cm_n_valid[direct])) && all(z$stalk_length_cm_n_valid[!direct] == 10L),
         "Stalk sampling basis differs from the approved freeze.")
  means <- tapply(s$stalk_length_cm, s$bed_id, mean)
  spreads <- tapply(s$stalk_length_cm, s$bed_id, stats::IQR)
  assert(setequal(names(means), z$bed_id[!direct]) &&
           isTRUE(all.equal(as.vector(means[z$bed_id[!direct]]), z$stalk_length_cm_mean[!direct])) &&
           isTRUE(all.equal(as.vector(spreads[z$bed_id[!direct]]), z$stalk_length_cm_iqr[!direct])),
         "Stalk length summaries disagree with the organ samples.")
  groups <- split(z, key(z$species_group, z$season))
  overview <- do.call(rbind, lapply(groups, function(x) {
    reps <- x$season[1] != 1L
    data.frame(Crop = public_crop(x$species_group[1]), Season = x$season[1],
      `Measurement basis` = if (reps) "Mean of ten stalks per bed" else "Direct bed-level value",
      Beds = nrow(x), `Individual stalk measurements` = if (reps) fmt(sum(x$stalk_length_cm_n_valid)) else "Bed values only",
      `Minimum (cm)` = leaf_number(min(x$stalk_length_cm_mean)), `Median (cm)` = leaf_number(median(x$stalk_length_cm_mean)),
      `Maximum (cm)` = leaf_number(max(x$stalk_length_cm_mean)), check.names = FALSE)
  }))
  repeated <- groups[vapply(groups, function(x) x$season[1] != 1L, TRUE)]
  sx <- function(x) 190 + 690 * x / 140
  y <- 53 + 44 * (seq_along(repeated) - 1)
  graph <- vapply(seq_along(repeated), function(i) {
    a <- repeated[[i]]
    # Fixed vertical offsets make overlapping bed marks easier to see.
    a <- a[order(a$stalk_length_cm_mean, a$entry_name, a$block), ]
    vals <- a$stalk_length_cm_mean
    tip <- paste(a$entry_name, "·", a$location, "· Block", a$block, "·", leaf_number(vals), "cm")
    paste0('<text x="12" y="', y[i] + 4, '">', esc(paste(public_crop(a$species_group[1]), "· Season", a$season[1])), '</text>',
      '<line class="rowline" x1="190" x2="880" y1="', y[i], '" y2="', y[i], '"/>',
      join(paste0('<g><title>', esc(tip), '</title><circle cx="', sx(vals), '" cy="',
        y[i] + rep(c(-7, 0, 7), length.out = nrow(a)), '" r="3.4" fill="#26715d" fill-opacity=".57"/></g>')),
      '<line x1="', sx(median(vals)), '" x2="', sx(median(vals)), '" y1="', y[i] - 13,
      '" y2="', y[i] + 13, '" stroke="#172e25" stroke-width="2.4"/>')
  }, "")
  ticks <- seq(0, 140, 20)
  detail <- lapply(unique(z$species_group), function(crop) {
    a <- z[z$species_group == crop, ]
    a <- a[order(a$entry_name, a$season, a$location, a$block), ]
    table <- data.frame(Entry = a$entry_name, Season = a$season, Site = a$location, Block = a$block,
      `Bed stalk length (cm)` = leaf_number(a$stalk_length_cm_mean),
      `Measured stalks` = ifelse(is.na(a$stalk_length_cm_n_valid), "Direct value", a$stalk_length_cm_n_valid),
      `Within-bed IQR (cm)` = ifelse(is.na(a$stalk_length_cm_iqr), "Bed value only", leaf_number(a$stalk_length_cm_iqr)),
      check.names = FALSE)
    disclosure(paste(public_crop(crop), "· Bed stalk lengths and within-bed spread"),
      report_table(table, paste(esc(public_crop(crop)), "· Inflorescence stalk length by field bed"),
        note = "Season 1 recorded one value per bed. Seasons 2 and 3 used means of ten measured stalks. The within-bed IQR uses individual stalk lengths and is the difference between their third and first quartiles."))
  })
  paste0('<h3 id="stalk-length">Inflorescence stalk length and measurement basis</h3>',
    report_table(overview, "Table 7C · Inflorescence stalk length by crop, season and measurement basis",
      "stalk-length-summary", note = "Season 1 recorded one value per bed. Seasons 2 and 3 summarise bed means from individual stalk measurements."),
    '<aside class="rule-note" id="stalk-source-note"><p><b>Reading the Season 1 stalk lengths.</b> The source records give 1.00 cm for all ',
    sum(direct), ' eligible beds (78 amaranth and six Ethiopian kales). The questionnaire collected one positive decimal value in centimetres per bed, with no default or calculation. ',
    'The individual readings behind these reported bed values are unavailable, and the uniformity remains to be explained. ',
    'Table 7C retains those reported values separately. Figure 6C compares the verified means of ten individually recorded stalks per bed in Seasons 2 and 3.</p></aside>',
    '<figure class="timing-figure" id="stalk-length-figure"><figcaption><b>Figure 6C · Repeat-based inflorescence stalk lengths in Seasons 2 and 3</b><br>',
    'Each dot represents a bed mean from ten stalks. Vertical offsets separate marks visually. The short vertical line is the median of the bed means. ',
    '<a href="#stalk-length-summary">Table 7C</a> gives the separately reported Season 1 values.</figcaption>',
    timing_plot(paste0(join(graph), join(paste0('<text class="axis" x="', sx(ticks),
      '" y="222" text-anchor="middle">', ticks, '</text>')),
      '<text class="axis" x="535" y="241" text-anchor="middle">Bed mean stalk length (cm)</text>'),
      910, 251, "Repeat-based inflorescence stalk length by crop and season"), '</figure>', join(detail))
}

inflorescence_descriptors <- function(d, p, design) {
  f <- field_descriptor_data(d, p, design, "inflorescence")
  z <- f$answers
  env <- site_calendar(design)
  crop_names <- unique(design$entries$species_group)
  crops <- crop_names[crop_names %in% z$species_group]
  profiles <- lapply(seq_along(crops), function(i) {
    crop <- crops[i]
    y <- z[z$species_group == crop, ]
    q <- intersect(names(f$labels), unique(y$question))
    sections <- lapply(seq_along(q), function(j) {
      field <- q[j]
      w <- y[y$question == field, ]
      label <- f$labels[[field]]
      id <- paste0(i, "-", j)
      multi <- field %in% f$multi
      graphic <- if (crop == "Ethiopian kales" && field == "stalk_color")
        '<p class="note"><a href="#kale-stalk-colour">Figure 6D shows the stalk-colour records for all 18 beds.</a></p>' else
        descriptor_mosaic(w, label, crop, env)
      frequencies <- descriptor_frequency(w, label, crop, env, f$options,
        paste0("flower-options-", id), if (multi) "multi" else "single")
      combinations <- if (multi) descriptor_frequency(w, label, crop, env, f$options,
        paste0("flower-combinations-", id), "sets") else ""
      disclosure(label, c(graphic, frequencies, combinations))
    })
    disclosure(paste(public_crop(crop), "· Flowering descriptors"), sections)
  })
  summary <- do.call(rbind, lapply(split(z, key(z$species_group, z$question)), function(y) {
    freq <- sort(table(y$state), decreasing = TRUE)
    data.frame(Crop = public_crop(y$species_group[1]), Descriptor = unname(f$labels[y$question[1]]),
      `Answered beds` = nrow(y), `Recorded responses and bed counts` =
        paste(paste0(names(freq), " (", as.integer(freq), ")"), collapse = " · "), check.names = FALSE)
  }))
  kale <- z[z$species_group == "Ethiopian kales" & z$question == "stalk_color", ]
  light <- sum(kale$state == "Light-green")
  eligible <- sum(vapply(kale$season, function(s) "Light-green" %in%
    f$options[[key("Ethiopian kales", "stalk_color", s)]], TRUE))
  paste0('<h3 id="flowering-descriptors">Flower and inflorescence descriptors</h3>',
    '<p>The stalk-colour choice list expanded after Season 1. Purple became available for amaranth, and Light-green became available for Ethiopian kales. ',
    'An option contributes to the frequency denominator only where the questionnaire offered it. ',
    'Light-green was recorded on ', light, ' of ', eligible, ' eligible kale beds.</p>',
    report_table(summary, "Table 7D · Recorded flower and inflorescence responses by crop", "flowering-descriptor-summary",
      note = paste("Parentheses give the number of beds with that response. A plus sign joins colours selected together on a bed.",
        "These crop totals describe the observed responses across the applicable settings. See the detailed tables for seasonal option availability.")),
    '<p>All 18 Ethiopian kales beds were recorded as Intermediate for flowering stalk branching. ',
    'All 90 pumpkin beds recorded Morning for time of day of flowering and Dioecious for the questionnaire sex category. ',
    '</p><p class="note" id="pumpkin-sex-note">“Dioecious” reproduces the questionnaire category selected for pumpkin. Its biological interpretation requires field confirmation. The first-flowering date uses the separate instruction to record the first female flower.</p>',
    descriptor_mosaic(kale, f$labels[["stalk_color"]], "Ethiopian kales", env,
      anchor = "kale-stalk-colour", number = "6D"),
    '<p class="screen-note">Expand a crop for swatches, bed-level mosaics and the exact counts for each offered response.</p>',
    '<p class="note print-note">The HTML catalogue includes complete response frequencies and bed-level colour mosaics.</p>', join(profiles))
}

developmental_section <- function(d, p, design) {
  timing <- timing_data(d, design)
  b <- timing$beds
  e <- design$entries
  crops <- unique(e$species_group)
  env <- site_calendar(design)
  das <- paste0(timing$events, "_das")
  label <- unname(timing$labels)
  definitions <- data.frame(Event = label, `Recorded endpoint` = c(
    "First flower emergence. For pumpkin, the first female flower.",
    "Date at 50% flowering. The pumpkin question uses the general flowering wording in Seasons 2 and 3.",
    "Date when 50% of plants had pods, siliques or fruits.",
    "Date when pods, siliques or fruits changed colour in over 50% of plants.",
    "First harvest date. For pumpkin, harvest at the commercial stage.",
    "Last recorded harvest date for African nightshade."),
    `Season 1 beds` = vapply(das, function(n) sum(!is.na(b[[n]][b$season == 1L])), 0L),
    `Season 2 beds` = vapply(das, function(n) sum(!is.na(b[[n]][b$season == 2L])), 0L),
    `Season 3 beds` = vapply(das, function(n) sum(!is.na(b[[n]][b$season == 3L])), 0L),
    check.names = FALSE)
  reversal <- flowering_site_timing(b, "Amaranth", featured = TRUE)
  reversed <- sum(reversal$differences[["Season 1"]] < 0 & reversal$differences[["Season 2"]] > 0)
  pumpkin <- b[b$entry_name == "Pumpkin A", ]
  horizons <- setNames(vapply(crops, function(crop) {
    if (crop == "Cowpea") return(120)
    ceiling(max(unlist(b[b$species_group == crop, das]), na.rm = TRUE) / 20) * 20
  }, 0), crops)
  late <- b[b$maturity_date_das %in% 455L, ]
  assert(nrow(late) == 1L && late$entry_name == "Wakamba" &&
           all(unlist(b[b$species_group == "Cowpea" & b$bed_id != late$bed_id, das]) <= 120, na.rm = TRUE),
         "Cowpea timing display window requires review.")
  crop_maturity <- b$maturity_date_das[b$species_group == "Cowpea"]
  before <- b[which(b$maturity_to_first_harvest_days < 0L), ]
  early_harvest <- data.frame(Crop = public_crop(before$species_group), Entry = before$entry_name,
    Season = before$season, Site = before$location, Block = before$block,
    `First harvest date` = timing_date(before$first_harvest_date),
    `Colour-change maturity date` = timing_date(before$maturity_date),
    `Harvest before maturity (days)` = -before$maturity_to_first_harvest_days, check.names = FALSE)
  nightshade <- b[b$species_group == "African Nightshade", ]
  harvest <- do.call(rbind, lapply(split(nightshade, nightshade$entry_name), function(z) {
    data.frame(Entry = z$entry_name[1], `Beds with both harvest dates` = nrow(z),
      `Median first harvest day after sowing` = median(z$first_harvest_date_das),
      `Median last harvest day after sowing` = median(z$last_harvest_date_das),
      `Median harvest span (days)` = median(z$recorded_harvest_span_days),
      `Shortest span (days)` = min(z$recorded_harvest_span_days),
      `Longest span (days)` = max(z$recorded_harvest_span_days), check.names = FALSE)
  }))
  atlas <- lapply(crops, function(crop) {
    indices <- which(e$species_group == crop)
    profiles <- lapply(indices, function(i) {
      z <- b[b$entry_id == e$entry_id[i], ]
      fig <- if (e$entry_name[i] == "Pumpkin A")
        '<p class="note"><a href="#pumpkin-timing-calendar">Figure 6B shows the Pumpkin A developmental calendar.</a></p>' else
        timing_calendar(z, timing, env, horizons[[crop]])
      date_note <- if (any(z$maturity_date_das == 455L, na.rm = TRUE))
        '<p class="note">See the <a href="#wakamba-maturity">note on the recorded Season 3 Essunza maturity date</a>.</p>'
      disclosure(paste(e$entry_name[i], "· Developmental calendar and dates"),
        c(date_note, fig, timing_tables(z, timing, i)), paste0("timing-profile-", e$entry_id[i]))
    })
    disclosure(paste(public_crop(crop), "·", length(indices), if (length(indices) == 1L) "entry" else "entries"), profiles)
  })
  paste0('<section id="developmental-timing"><span class="tag">06 · Flowering and developmental timing</span>',
    '<h2>When did the recorded developmental events occur?</h2>',
    '<p class="lede">The catalogue links ', fmt(sum(!is.na(as.matrix(b[das])))), ' dated field events on ',
    fmt(nrow(b)), ' beds to their location-, entry- and season-specific nursery sowing dates. ',
    'Every entry has three beds in each of six site-seasons. Event coverage follows the seasonal questionnaires.</p>',
    report_table(definitions, "Table 7 · Developmental event definitions and contributing beds",
      "developmental-event-definitions", note = paste("The three season columns count beds with a recorded date.",
        "All plots and elapsed-day summaries use the matching nursery sowing date as Day 0.")),
    '<p>Amaranth contributes flowering dates. The Fruit section covered seven other crops. First harvest dates are available for pumpkin and African nightshade, and last harvest dates for African nightshade. ',
    'Pumpkin’s 50% flowering date is available in Seasons 2 and 3.</p>',
    '<h3>Which site flowered first depended on the season</h3>',
    '<p>In all ', reversed, ' amaranth entries, first flowering was earlier at Emmaloba in Season 1 and earlier at Essunza in Season 2, comparing the median of three beds per site. ',
    'Across entries, the median difference shifted from ', abs(median(reversal$differences[["Season 1"]])),
    ' days earlier at Emmaloba to ', median(reversal$differences[["Season 2"]]), ' days earlier at Essunza. ',
    'Season 3 showed both directions. The comparisons describe the observed site-seasons and their respective sowing dates.</p>',
    reversal$figure,
    '<div id="first-flowering-comparisons">',
    disclosure("First flowering comparisons for the other seven crops", c(
      '<p class="note">The plots show each entry in each season, with both site medians in the accompanying tables. Each crop uses one scale across its three seasons.</p>',
      lapply(setdiff(crops, "Amaranth"), function(crop)
        disclosure(paste(public_crop(crop), "· First flowering by site"), flowering_site_timing(b, crop)$figure)))),
    '</div>',
    '<h3>Harvest and colour-change maturity are distinct events</h3>',
    '<p>On two beds, first harvest preceded colour-change maturity by one or two days. The pumpkin harvest endpoint refers to commercial-stage harvest. ',
    'Maturity uses colour change in over half the plants, so the two recorded dates need separate interpretation.</p>',
    report_table(early_harvest, "Table 7A · Beds where first harvest preceded colour-change maturity",
      "harvest-before-maturity", note = "The difference is the maturity date minus the first harvest date."),
    timing_calendar(pumpkin, timing, env, horizons[["Pumpkin"]], featured = TRUE),
    report_table(harvest, "Table 7B · African nightshade harvest timing and recorded harvest spans",
      "nightshade-harvest", note = paste("The two harvest-day columns use days after sowing.",
        "The harvest span is the last harvest date minus the first harvest date on each bed.")),
    '<div class="rule-note" id="wakamba-maturity"><p><b>Wakamba maturity date for confirmation.</b> The Season 3 Wakamba bed at Essunza in Block 3 records ',
    timing_date(late$maturity_date), ', Day ', late$maturity_date_das, ' after sowing on ', timing_date(late$sowing_date), '. ',
    'The other 71 cowpea beds recorded maturity from Day ', min(crop_maturity[crop_maturity != 455L]),
    ' through Day ', max(crop_maturity[crop_maturity != 455L]), '. The cowpea median was Day ',
    median(crop_maturity), ' with all 72 values and Day ', median(crop_maturity[crop_maturity != 455L]),
    ' with the other 71. The exact date and derived intervals are retained. The field date remains to be confirmed.</p></div>',
    '<h3 id="timing-profiles">Developmental calendars and dates for all 39 entries</h3>',
    '<p class="screen-note">Expand a crop and entry for its bed-level calendar, site-season summaries, exact dates and intervals.</p>',
    '<p class="note print-note">The HTML catalogue includes the bed calendars and exact dates for all 39 entries.</p>', join(atlas),
    stalk_section(d, design), inflorescence_descriptors(d, p, design),
    '<p class="note">The sowing-aligned flowering summaries adapt the developmental timing reported in published characterisation work. ',
    '<a href="https://doi.org/10.1155/2017/6460498">Ngomuo et al. (2017)</a>.</p></section>')
}

architecture_data <- function(d, design) {
  traits <- data.frame(
    field = c("plant_height_cm", "plant_breadth_cm", "primary_branches_per_plant",
      "plant_height_breadth_ratio", "main_vine_length_cm", "laterals_per_plant"),
    label = c("Plant height (cm)", "Canopy breadth (cm)", "Primary branches per plant",
      "Height-to-breadth ratio", "Main vine length (cm)", "Laterals per plant"))
  plants <- d$plant_samples
  vines <- d$plant_reproductive_samples[d$plant_reproductive_samples$species_group == "Pumpkin", ]
  b <- d$plant_summary
  v <- d$plant_reproductive_summary[d$plant_reproductive_summary$species_group == "Pumpkin", ]
  height_crops <- c("African Nightshade", "Amaranth", "Ethiopian kales", "Jute mallow", "Spider plant")
  breadth_crops <- c("African Nightshade", "Ethiopian kales", "Jute mallow", "Spider plant")
  assert(setequal(b$bed_id, design$beds$bed_id[design$beds$species_group %in% height_crops]) &&
    setequal(v$bed_id, design$beds$bed_id[design$beds$species_group == "Pumpkin"]) &&
    !anyDuplicated(c(b$bed_id, v$bed_id)) && nrow(plants) == 4592L && nrow(vines) == 180L,
    "Architecture records differ from the frozen bed design.")
  assert(identical(!is.na(plants$plant_breadth_cm), plants$species_group %in% breadth_crops) &&
    identical(!is.na(plants$primary_branches_per_plant), plants$species_group == "African Nightshade") &&
    isTRUE(all.equal(plants$plant_height_cm / plants$plant_breadth_cm, plants$plant_height_breadth_ratio)) &&
    all(plants$plant_height_cm > 0) && all(plants$plant_breadth_cm > 0, na.rm = TRUE) &&
    all(vines$main_vine_length_cm > 0) && all(vines$laterals_per_plant >= 0),
    "Architecture measures do not match the seasonal question scope.")
  shallow <- b$plant_height_cm_n_valid < 10L
  assert(sum(shallow) == 16L && sum(b$plant_height_cm_n_valid == 1L) == 2L &&
    all(b$species_group[shallow] == "Amaranth" & b$season[shallow] == 1L & b$location[shallow] == "Emmaloba") &&
    sum(v$season == 1L) == 30L &&
    all(v$measurement_basis[v$season == 1L] == "S1_direct_architecture_plus_repeated_reproductive_count") &&
    all(v$measurement_basis[v$season > 1L] == "repeated_samples"),
    "Architecture sampling modes differ from the freeze.")
  bed_traits <- lapply(seq_len(nrow(traits)), function(i) {
    field <- traits$field[i]
    bed <- if (i <= 4L) b else v
    s <- if (i <= 4L) plants else vines
    by_bed <- split(s[[field]], factor(s$bed_id, levels = bed$bed_id))
    computed <- vapply(by_bed, function(x) {
      x <- x[!is.na(x)]
      c(n = length(x), centre = if (length(x)) mean(x) else NA_real_)
    }, numeric(2))
    direct <- i > 4L & bed$season == 1L
    n <- bed[[paste0(field, "_n_valid")]]
    centre <- bed[[paste0(field, "_mean")]]
    sampled <- !direct & !is.na(centre)
    assert(!anyNA(match(s$bed_id, bed$bed_id)) &&
      identical(as.integer(computed["n", sampled]), as.integer(n[sampled])) &&
      isTRUE(all.equal(unname(computed["centre", sampled]), centre[sampled])) &&
      all(!is.na(centre[direct]) & is.na(n[direct])) && all(computed["n", direct] == 0L) &&
      (i <= 4L || all(n[sampled] == 3L)),
      paste("Architecture sampling or bed centre mismatch:", field))
    keep <- direct | sampled
    data.frame(bed[keep, c("species_group", "entry_id", "entry_name", "season", "location", "block", "bed_id")],
      trait = field, label = traits$label[i], n = n[keep], value = centre[keep],
      direct = direct[keep], median = bed[[paste0(field, "_median")]][keep],
      sd = bed[[paste0(field, "_sd")]][keep], iqr = bed[[paste0(field, "_iqr")]][keep],
      low = bed[[paste0(field, "_min")]][keep], high = bed[[paste0(field, "_max")]][keep])
  })
  records <- do.call(rbind, bed_traits)
  settings <- aggregate(value ~ species_group + entry_id + entry_name + season + location + trait,
    records, median)
  list(traits = traits, records = records, settings = settings, plants = plants, vines = vines,
    height_crops = height_crops)
}

architecture_strip <- function(z, heading, unit_label, ticks, sample_label = "sampled plants",
                               mark_below = 10L, empty_label = "Not requested") {
  env <- expand.grid(location = c("Emmaloba", "Essunza"), season = 1:3, stringsAsFactors = FALSE)
  assert(all(z$value >= min(ticks) & z$value <= max(ticks)), paste("Architecture strip scale omits data:", heading))
  sx <- function(x) 112 + (x - min(ticks)) / diff(range(ticks)) * 258
  rows <- seq(27, by = 28, length.out = nrow(env))
  palette <- c("#266f5f", "#a8601e", "#7560a0")
  rules <- paste0('<line class="arch-grid" x1="', sx(ticks), '" x2="', sx(ticks), '" y1="14" y2="183"/>',
    '<text class="arch-axis" x="', sx(ticks), '" y="199" text-anchor="middle">', ticks, '</text>')
  dots <- lapply(seq_len(nrow(env)), function(i) {
    w <- z[z$season == env$season[i] & z$location == env$location[i], ]
    w <- w[order(w$value, w$entry_name, w$block), ]
    y <- rows[i]
    marks <- vapply(seq_len(nrow(w)), function(j) {
      a <- w[j, ]
      label <- paste(a$entry_name, paste("Season", a$season), a$location, paste("Block", a$block),
        leaf_number(a$value), paste(a$n, sample_label), sep = " · ")
      leaf_marker(sx(a$value), y + rep(c(-7, 2, 7, -2), length.out = nrow(w))[j],
        if (a$n < mark_below) "#ffffff" else palette[a$season], "circle", label)
    }, "")
    mid <- sx(median(w$value))
    paste0('<line class="arch-grid" x1="112" x2="370" y1="', y, '" y2="', y, '"/>',
      '<text class="arch-axis" x="104" y="', y + 4, '" text-anchor="end">S', env$season[i], ' · ',
      env$location[i], '</text>', join(marks),
      if (nrow(w)) paste0('<line class="arch-median" x1="', mid, '" x2="', mid,
        '" y1="', y - 10, '" y2="', y + 10, '"/>') else
        paste0('<text class="arch-axis" x="241" y="', y + 4, '" text-anchor="middle">', esc(empty_label), '</text>'))
  })
  paste0('<div class="arch-panel"><h4>', esc(heading), '</h4>',
    '<svg viewBox="0 0 392 225" role="img" aria-label="', esc(paste(heading, unit_label, "by site and season")), '">',
    join(rules), join(dots),
    '<text class="arch-axis" x="241" y="219" text-anchor="middle">', esc(unit_label), '</text></svg></div>')
}

architecture_plane <- function(z, heading, axis, ticks, palette, quadrant = NULL, equal = FALSE) {
  x <- function(v) 55 + (v - min(ticks$x)) / diff(range(ticks$x)) * 239
  y <- function(v) 165 - (v - min(ticks$y)) / diff(range(ticks$y)) * 145
  assert(all(z$x >= min(ticks$x) & z$x <= max(ticks$x) & z$y >= min(ticks$y) & z$y <= max(ticks$y)),
    paste("Architecture chart scales omit data:", heading))
  rule <- function(t) ifelse(min(t) < 0 & t == 0, "arch-zero", "arch-grid")
  shade <- if (!is.null(quadrant)) {
    side <- if (quadrant[1] < 0) min(ticks$x) else max(ticks$x)
    vertical <- if (quadrant[2] < 0) min(ticks$y) else max(ticks$y)
    paste0('<rect x="', min(x(0), x(side)), '" y="', min(y(0), y(vertical)),
      '" width="', abs(x(side) - x(0)), '" height="', abs(y(vertical) - y(0)),
      '" fill="#e9f3ec"/>')
  }
  grid <- c(
    paste0('<line class="', rule(ticks$x), '" x1="', x(ticks$x), '" x2="', x(ticks$x), '" y1="20" y2="165"/>',
      '<text class="arch-axis" x="', x(ticks$x), '" y="183" text-anchor="middle">', ticks$x, '</text>'),
    paste0('<line class="', rule(ticks$y), '" x1="55" x2="294" y1="', y(ticks$y), '" y2="', y(ticks$y), '"/>',
      '<text class="arch-axis" x="48" y="', y(ticks$y) + 4, '" text-anchor="end">', ticks$y, '</text>'))
  marks <- vapply(seq_len(nrow(z)), function(i) {
    a <- z[i, ]
    label <- paste(a$entry_name, a$context, leaf_number(a$x), leaf_number(a$y), sep = " · ")
    leaf_marker(x(a$x), y(a$y), palette[i], a$shape, label)
  }, "")
  paste0('<div class="arch-panel"><h4>', esc(heading), '</h4>',
    '<svg viewBox="0 0 315 215" role="img" aria-label="', esc(paste(heading, axis$x, "and", axis$y)), '">',
    shade, join(grid),
    if (equal) paste0('<line class="arch-zero" data-reference="equal-dimensions" x1="', x(0), '" y1="', y(0), '" x2="',
      x(min(max(ticks$x), max(ticks$y))), '" y2="', y(min(max(ticks$x), max(ticks$y))), '"/>'),
    join(marks),
    '<text class="arch-axis" x="174" y="204" text-anchor="middle">', esc(axis$x), '</text>',
    '<text class="arch-axis" x="14" y="93" text-anchor="middle" transform="rotate(-90 14 93)">', esc(axis$y),
    '</text></svg></div>')
}

architecture_entry_tables <- function(records, settings, entry) {
  title <- paste0(esc(entry$entry_label), " (", esc(public_crop(entry$species_group)), ")")
  height <- records[records$trait == "plant_height_cm", ]
  height_plot <- if (nrow(height)) paste0(
    '<figure class="arch-single arch-entry-height"><figcaption><b>', title, ' · Plant height across sites and seasons</b><br>',
    'Each dot is one bed mean. The dark tick marks the median of three beds. Open dots indicate fewer than ten plants. S1, S2 and S3 identify seasons.</figcaption>',
    architecture_strip(height, "Three beds per site and season", "Bed mean plant height (cm)", seq(0, 200, 50)),
    '</figure>')
  env <- unique(settings[c("season", "location")])
  env <- env[order(env$season, env$location), ]
  summary <- data.frame(Season = env$season, Site = env$location, Beds = 3L)
  if (any(records$direct)) summary[["Measurement basis"]] <- ifelse(env$season == 1L,
    "Reported bed values", "Means of three plants per bed")
  for (trait in unique(records$trait)) {
    w <- settings[settings$trait == trait, ]
    label <- records$label[match(trait, records$trait)]
    summary[[label]] <- leaf_number(w$value[match(key(env$season, env$location), key(w$season, w$location))])
  }
  detail <- records[order(records$season, records$location, records$block), ]
  numbers <- function(x) ifelse(is.na(x), "—", leaf_number(x))
  bed_table <- data.frame(Season = detail$season, Site = detail$location, Block = detail$block,
    Trait = detail$label, "Bed value" = leaf_number(detail$value),
    "Plants sampled" = ifelse(detail$direct, "Unavailable", detail$n),
    "Plant minimum" = numbers(detail$low), "Plant maximum" = numbers(detail$high),
    "Within-bed IQR" = numbers(detail$iqr), "Plant median" = numbers(detail$median),
    "Plant SD" = numbers(detail$sd), check.names = FALSE)
  if (any(detail$direct)) bed_table$Basis <- ifelse(detail$direct, "Reported", "Mean")
  c(height_plot, report_table(summary, paste(title, "· Architecture by site and season"),
    note = paste("Values are medians of the three bed values at each site in each season.",
      if (any(records$direct)) "Season 1 uses reported values. Seasons 2 and 3 use bed means." else
        "Every bed value is the mean of its sampled plants.")),
    disclosure("Bed values, sample counts and within-bed spread",
      report_table(bed_table, paste(title, "· Architecture by field bed"),
        note = paste("IQR is the difference between the 75th and 25th percentiles of the sampled plants.",
          "SD is the sample standard deviation. SD and IQR are reported for beds with at least two measured plants. A dash denotes an unavailable statistic.",
          if (any(detail$trait == "plant_height_breadth_ratio"))
            "Height-to-breadth ratios are calculated on individual plants before summarising by bed." else ""))))
}

architecture_wide <- function(settings, crop) {
  reshape(settings[settings$species_group == crop, c("entry_name", "season", "location", "trait", "value")],
    idvar = c("entry_name", "season", "location"), timevar = "trait", direction = "wide")
}

architecture_site_contrasts <- function(settings) {
  crops <- sort(unique(settings$species_group[settings$trait == "plant_breadth_cm"]))
  z <- do.call(rbind, lapply(crops, function(crop) {
    w <- architecture_wide(settings, crop)
    paired <- merge(w[w$location == "Emmaloba", ], w[w$location == "Essunza", ],
      by = c("entry_name", "season"), suffixes = c(".em", ".es"))
    data.frame(crop = crop, entry_name = paired$entry_name, season = paired$season,
      x = paired$value.plant_breadth_cm.em - paired$value.plant_breadth_cm.es,
      y = paired$value.plant_height_cm.em - paired$value.plant_height_cm.es)
  }))
  z$shape <- c("circle", "diamond", "triangle")[z$season]
  z$context <- paste("Season", z$season)
  jute <- z[z$crop == "Jute mallow", ]
  same <- with(jute, c(sum(season == 2L & x < 0 & y < 0), sum(season == 3L & x > 0 & y > 0)))
  exact <- data.frame(Crop = public_crop(z$crop), Entry = z$entry_name, Season = z$season,
    "Canopy breadth difference (cm)" = leaf_number(z$x), "Height difference (cm)" = leaf_number(z$y),
    check.names = FALSE)
  palette <- c("#266f5f", "#a8601e", "#7560a0")
  paste0('<div class="arch-topic"><h3>Site differences in plant height and canopy breadth</h3>',
    '<p>At 50% flowering, ', same[1], ' of seven jute mallow entries were shorter and narrower at Emmaloba in Season 2. ',
    'In Season 3, all ', same[2], ' were taller and broader there. The panels keep the crops separate because their measurement protocols differ.</p>',
    '<figure id="architecture-site-contrasts"><figcaption><b>Figure 7B · Emmaloba minus Essunza for height and canopy breadth</b><br>',
    'The figure covers all three crops with both traits. Each point is an entry in one season. The difference uses the median of three bed means at each site. ',
    'A positive value means the plants were taller or broader at Emmaloba. All panels use the same scales. ',
    reference_line_key("Zero difference on the corresponding axis."), '</figcaption>',
    '<div class="leaf-key"><span><b style="color:#266f5f">●</b> Season 1</span>',
    '<span><b style="color:#a8601e">◆</b> Season 2</span><span><b style="color:#7560a0">▲</b> Season 3</span></div>',
    '<div class="arch-panels arch-three">', join(lapply(crops, function(crop) {
      panel <- z[z$crop == crop, ]
      architecture_plane(panel, paste0(public_crop(crop), " · ", length(unique(panel$entry_name)),
        if (length(unique(panel$entry_name)) == 1L) " entry" else " entries"),
        list(x = "Canopy breadth difference (cm)", y = "Height difference (cm)"),
        list(x = seq(-60, 60, 30), y = seq(-60, 60, 30)), palette[panel$season])
    })), '</div></figure></div>',
    disclosure("Exact site differences for all ten entries", report_table(exact,
      "Plant architecture · Emmaloba minus Essunza", "architecture-site-contrasts-exact",
      note = "Each difference subtracts the Essunza median of three bed means from the matching Emmaloba median.")))
}

architecture_canopy <- function(records, plants) {
  breadth <- records[records$trait == "plant_breadth_cm", ]
  height <- records[records$trait == "plant_height_cm", ]
  breadth$x <- breadth$value
  breadth$y <- height$value[match(breadth$bed_id, height$bed_id)]
  breadth$shape <- ifelse(breadth$location == "Emmaloba", "circle", "diamond")
  breadth$context <- paste("Season", breadth$season, breadth$location, "Block", breadth$block)
  palette <- c("#266f5f", "#a8601e", "#7560a0")
  narrow <- plants[which.min(plants$plant_breadth_cm), ]
  others <- plants[plants$bed_id == narrow$bed_id & plants$sample_position != narrow$sample_position, ]
  ratio <- mean(c(others$plant_height_breadth_ratio, narrow$plant_height_breadth_ratio))
  assert(narrow$entry_name == "Red stem JM" && narrow$season == 2L && narrow$location == "Essunza" &&
    narrow$block == 1L && narrow$sample_position == 2L && narrow$plant_breadth_cm == 6.5,
    "Review the canopy reading note against the retained records.")
  paste0('<div class="arch-topic"><h3>Canopy breadth adds a second dimension to stature</h3>',
    '<p>The entry profiles report the mean of the individual plants’ height-to-breadth ratios on each bed. ',
    '<a href="#kale-leaf-inset">Figure 5B</a> reports the separate measurements of Ethiopian kale leaf blades.</p>',
    '<figure id="architecture-canopy"><figcaption><b>Figure 7C · Paired bed means of plant height and canopy breadth</b><br>',
    'African nightshade, Ethiopian kales and jute mallow are the three crops with recorded canopy breadth. ',
    'Each point is one of the 180 beds. Height and breadth are averaged over the same ten plants. All panels use the same scales. ',
    'Shape identifies the site and colour identifies the season.</figcaption>',
    '<div class="leaf-key"><span>● Emmaloba</span><span>◆ Essunza</span><span><b style="color:#266f5f">●</b> Season 1</span>',
    '<span><b style="color:#a8601e">●</b> Season 2</span><span><b style="color:#7560a0">●</b> Season 3</span></div>',
    '<div class="arch-panels arch-three">', join(lapply(split(breadth, breadth$species_group), function(z)
      architecture_plane(z, public_crop(z$species_group[1]), list(x = "Bed mean canopy breadth (cm)", y = "Bed mean plant height (cm)"),
        list(x = seq(0, 120, 30), y = seq(0, 140, 35)), palette[z$season]))), '</div></figure>',
    '<aside class="rule-note" id="architecture-narrow-canopy"><p><b>Reading the Red stem jute mallow ratio.</b> In Season 2 at Essunza, Block 1, one plant was recorded at ',
    leaf_number(narrow$plant_height_cm), ' cm tall and ', leaf_number(narrow$plant_breadth_cm),
    ' cm wide. The bed mean height-to-breadth ratio is ', leaf_number(ratio),
    ' with all ten plants and ', leaf_number(mean(others$plant_height_breadth_ratio)),
    ' with the other nine. The recorded breadth matches the source, and the reason for the narrow measurement remains open. ',
    'The full profiles retain all ten values.</p></aside></div>')
}

architecture_nightshade <- function(records, settings) {
  branches <- records[records$trait == "primary_branches_per_plant", ]
  w <- architecture_wide(settings, "African Nightshade")
  pair <- merge(w[w$entry_name != "Broad leaves", ], w[w$entry_name == "Broad leaves", ],
    by = c("season", "location"), suffixes = c(".sc", ".bl"))
  taller <- sum(pair$value.plant_height_cm.sc > pair$value.plant_height_cm.bl)
  more_branches <- sum(pair$value.primary_branches_per_plant.sc > pair$value.primary_branches_per_plant.bl)
  paste0('<div class="arch-topic"><h3>Height and branching in African nightshade</h3>',
    '<p><i>Solanum scabrum</i> GBK 054177M1 had the higher median height in ', taller,
    ' of six settings and the higher median primary branch count in ', more_branches,
    ', comparing the three bed means per entry in each setting.</p>',
    '<figure id="architecture-branches"><figcaption><b>Figure 7D · Primary branches per African nightshade plant</b><br>',
    'African nightshade is the only crop with a count of primary branches. Each dot is a bed mean from ten plants. The dark tick marks the median of three bed means for that row. ',
    'S1, S2 and S3 identify seasons. Small vertical offsets separate the dots.</figcaption><div class="arch-panels">',
    join(lapply(split(branches, branches$entry_name), function(z)
      architecture_strip(z, z$entry_name[1], "Bed mean primary branches per plant", seq(0, 16, 4)))),
    '</div></figure>',
    '<p class="note">The seasonal questionnaires use an integer field with the hint “number of primary branches”. ',
    'The question label includes “cm”. The exhibit reports the branch count specified in the hint. ',
    '<a href="#vegetative-branching">Figure 4B</a> shows the categorical branching scores recorded for amaranth.</p></div>')
}

architecture_pumpkin_levels <- function(z, trait, label, ticks) {
  z <- z[order(z$location, z$entry_name), ]
  reported <- z[[paste0("value.", trait)]]
  before <- z[[paste0("value.", trait, ".s2")]]
  after <- z[[paste0("value.", trait, ".s3")]]
  values <- c(reported, before, after)
  assert(all(is.finite(values) & values >= min(ticks) & values <= max(ticks)),
    paste("Pumpkin season chart scale omits data:", label))
  sx <- function(x) 128 + (x - min(ticks)) / diff(range(ticks)) * 272
  y <- rep(seq(53, by = 22, length.out = 5), times = 2) +
    ifelse(z$location == "Essunza", 137, 0)
  short <- sub("^.* (GBK .*)$", "\\1", z$entry_name)
  grid <- paste0('<line class="arch-grid" x1="', sx(ticks), '" x2="', sx(ticks),
    '" y1="40" y2="296"/><text class="arch-axis" x="', sx(ticks),
    '" y="315" text-anchor="middle">', ticks, '</text>')
  pairs <- vapply(seq_len(nrow(z)), function(i) {
    name <- paste(z$entry_name[i], z$location[i], sep = " · ")
    paste0('<text class="arch-axis" text-anchor="end" x="121" y="', y[i] + 4, '">', esc(short[i]), '</text>',
      '<line class="arch-grid" x1="128" x2="400" y1="', y[i], '" y2="', y[i], '"/>',
      '<line stroke="#688274" stroke-width="2" x1="', sx(before[i]), '" x2="', sx(after[i]),
      '" y1="', y[i] + 1, '" y2="', y[i] + 5, '"/>',
      leaf_marker(sx(reported[i]), y[i] - 7, "#ffffff", "triangle",
        paste(name, "Season 1", leaf_number(reported[i]), sep = " · ")),
      leaf_marker(sx(before[i]), y[i] + 1, "#a8601e", "circle",
        paste(name, "Season 2", leaf_number(before[i]), sep = " · ")),
      leaf_marker(sx(after[i]), y[i] + 5, "#7560a0", "diamond",
        paste(name, "Season 3", leaf_number(after[i]), sep = " · ")))
  }, "")
  paste0('<div class="arch-panel"><svg viewBox="0 0 420 345" role="img" aria-label="',
    esc(paste(label, "for five pumpkin entries at each site in Seasons 1, 2 and 3")), '">',
    '<text class="arch-axis arch-site" x="7" y="28">Emmaloba</text>',
    '<text class="arch-axis arch-site" x="7" y="165">Essunza</text>',
    join(grid), join(pairs),
    '<text class="arch-axis" x="264" y="338" text-anchor="middle">', esc(label), '</text></svg></div>')
}

architecture_pumpkin <- function(records, settings) {
  w <- architecture_wide(settings, "Pumpkin")
  z <- merge(w[w$season == 3L, ], w[w$season == 2L, ], by = c("entry_name", "location"), suffixes = c(".s3", ".s2"))
  z <- merge(z, w[w$season == 1L, setdiff(names(w), "season")], by = c("entry_name", "location"))
  assert(nrow(z) == 10L, "Pumpkin architecture requires the three seasons for each entry and site.")
  z$x <- z$value.main_vine_length_cm.s3 - z$value.main_vine_length_cm.s2
  z$y <- z$value.laterals_per_plant.s3 - z$value.laterals_per_plant.s2
  z$context <- z$location
  z$shape <- ifelse(z$location == "Emmaloba", "circle", "diamond")
  quadrant <- with(z, sum(x < 0 & y > 0))
  largest_drop <- z[which.min(z$x), ]
  exact <- lapply(c("main_vine_length_cm", "laterals_per_plant"), function(trait) {
    before <- z[[paste0("value.", trait, ".s2")]]
    after <- z[[paste0("value.", trait, ".s3")]]
    data.frame(Entry = z$entry_name, Site = z$location, "Season 1 (reported values)" = leaf_number(z[[paste0("value.", trait)]]),
      "Season 2" = leaf_number(before),
      "Season 3" = leaf_number(after), "Season 3 minus Season 2" = leaf_number(after - before), check.names = FALSE)
  })
  b <- records[records$species_group == "Pumpkin", ]
  basis <- do.call(rbind, lapply(split(b, key(b$season, b$trait)), function(w) {
    data.frame(Season = w$season[1], Trait = w$label[1],
      "Measurement basis" = if (all(w$direct)) "Reported bed values" else "Means of three plants per bed",
      Beds = nrow(w), "Median bed value" = leaf_number(median(w$value)),
      "Lowest bed value" = leaf_number(min(w$value)), "Highest bed value" = leaf_number(max(w$value)),
      check.names = FALSE)
  }))
  paste0('<div class="arch-topic"><h3>Laterals increased as main vines shortened in most pumpkin comparisons</h3>',
    '<p>Between Seasons 2 and 3, ', quadrant, ' of the ten entry-by-site comparisons shifted toward shorter main vines and more laterals. ',
    'The largest decrease in median main vine length was ', leaf_number(abs(largest_drop$x)), ' cm for ',
    esc(largest_drop$entry_name), ' at ', esc(largest_drop$location), '. Each comparison uses separate groups of beds across seasons.</p>',
    '<figure id="architecture-pumpkin"><figcaption><b>Figure 7E · Pumpkin main vine length and lateral counts across all three seasons</b><br>',
    'Each row shows one entry at one site. Season 1 marks are medians of three directly reported bed values. ',
    'Seasons 2 and 3 marks are medians of three bed means, with three plants measured per bed. The segment joins those two medians for the same entry and site, based on separately randomized beds.</figcaption>',
    '<div class="leaf-key"><span><b>△</b> Season 1 · Reported bed values</span><span><b style="color:#a8601e">●</b> Season 2 · Sampled plants</span><span><b style="color:#7560a0">◆</b> Season 3 · Sampled plants</span></div><div class="arch-panels">',
    architecture_pumpkin_levels(z, "main_vine_length_cm", "Median main vine length (cm)", seq(0, 1000, 200)),
    architecture_pumpkin_levels(z, "laterals_per_plant", "Median laterals per plant", seq(0, 24, 6)),
    '</div></figure></div>',
    disclosure("Exact pumpkin values and changes by entry and site",
      c(report_table(exact[[1]], "Pumpkin main vine length (cm) by entry and site", "architecture-pumpkin-vine-exact",
          note = "Season 1 uses the median of three reported bed values. Seasons 2 and 3 use the median of three means from measured plants."),
        report_table(exact[[2]], "Pumpkin laterals per plant by entry and site", "architecture-pumpkin-laterals-exact",
          note = "Season 1 uses the median of three reported bed values. Seasons 2 and 3 use the median of three means from measured plants."))),
    disclosure("Season 3 minus Season 2 · Change under the same sampling method",
      c('<figure id="architecture-pumpkin-changes"><figcaption><b>Figure 7F · Pumpkin architecture differences, Season 3 minus Season 2</b><br>',
        'Each point is one entry at one site. The horizontal axis shows the change in vine length, and the vertical axis shows the change in laterals per plant. ',
        reference_line_key("Zero change on the corresponding axis."),
        ' The shaded quadrant shows shorter main vines and more laterals. <a href="#architecture-pumpkin">Figure 7E</a> shows Season 1 separately because its values were reported directly for each bed.</figcaption>',
        '<div class="leaf-key"><span><b style="color:#266f5f">●</b> Emmaloba</span><span><b style="color:#7560a0">◆</b> Essunza</span></div><div class="arch-single">',
        architecture_plane(z, "Five entries at two sites", list(x = "Main vine length change (cm)", y = "Change in laterals per plant"),
          list(x = c(-600, -400, -200, 0, 100), y = seq(-2, 8, 2)),
          ifelse(z$location == "Emmaloba", "#266f5f", "#7560a0"), quadrant = c(-1, 1)),
        '</div><p class="note">For example, the median vine length for ', esc(largest_drop$entry_name), ' at ',
        esc(largest_drop$location), ' was ', leaf_number(largest_drop$value.main_vine_length_cm.s2), ' cm in Season 2 and ',
        leaf_number(largest_drop$value.main_vine_length_cm.s3), ' cm in Season 3. Its point appears at ',
        leaf_number(largest_drop$x), ' cm on the horizontal axis and +', leaf_number(largest_drop$y),
        ' laterals per plant on the vertical axis.</p></figure>')),
    report_table(basis, "Table 8A · Pumpkin architecture by season and measurement basis", "architecture-pumpkin-basis",
      note = "Each row uses 30 equally weighted beds across five entries and two sites. Season 1 values were reported once per bed. Seasons 2 and 3 use the mean of three measured plants per bed."),
    '<p class="note">The pumpkin descriptor sheet lists these measures as vegetative traits. All three questionnaires record them under Fruit and give no separate measurement date for them.</p>')
}

architecture_section <- function(d, design) {
  a <- architecture_data(d, design)
  b <- a$records
  st <- a$settings
  e <- design$entries[design$entries$entry_id %in% b$entry_id, ]
  height <- b[b$trait == "plant_height_cm", ]
  season_one <- height[height$species_group == "Amaranth" & height$season == 1L, ]
  shallow <- season_one$n < 10L
  depth <- rbind(tapply(season_one$value, season_one$location, median),
    tapply(season_one$value[!shallow], season_one$location[!shallow], median))
  short <- a$plants[which.min(a$plants$plant_height_cm), ]
  short_others <- a$plants$plant_height_cm[a$plants$bed_id == short$bed_id &
    a$plants$sample_position != short$sample_position]
  assert(short$season == 1L && short$location == "Essunza" && short$block == 3L &&
    short$plant_height_cm == 4.3 && length(short_others) == 9L,
    "Review the short amaranth reading note against the retained records.")
  atlas <- lapply(unique(e$species_group), function(crop) {
    entries <- e[e$species_group == crop, ]
    disclosure(paste(public_crop(crop), "·", nrow(entries), if (nrow(entries) == 1L) "entry" else "entries"),
      lapply(seq_len(nrow(entries)), function(i) {
        id <- entries$entry_id[i]
        disclosure(if (entries$entry_name[i] == entries$entry_label[i]) entries$entry_label[i] else
          paste(entries$entry_label[i], "·", entries$entry_name[i]),
          architecture_entry_tables(b[b$entry_id == id, ], st[st$entry_id == id, ], entries[i, ]))
      }))
  })
  coverage <- data.frame(
    Trait = c(a$traits$label[1:4], "Main vine length (cm) and laterals per plant"),
    Crops = c("African nightshade, amaranth, Ethiopian kales, jute mallow, spider plant",
      "African nightshade, Ethiopian kales, jute mallow", "African nightshade",
      "African nightshade, Ethiopian kales, jute mallow", "Pumpkin"),
    Beds = c(vapply(a$traits$field[1:4], function(v) sum(b$trait == v), integer(1)), sum(b$trait == "main_vine_length_cm")),
    "Plant records or reporting basis" = c(fmt(nrow(a$plants)), fmt(sum(!is.na(a$plants$plant_breadth_cm))),
      fmt(sum(!is.na(a$plants$primary_branches_per_plant))), fmt(sum(!is.na(a$plants$plant_height_breadth_ratio))),
      "30 reported bed values per trait in Season 1. 180 plants in Seasons 2 and 3."),
    check.names = FALSE)
  paste0('<section id="plant-architecture"><span class="tag">07 · Plant architecture</span>',
    '<h2>How did plant stature, canopy and branching vary?</h2>',
    '<p class="lede">Architecture measurements cover ', nrow(e), ' entries on ', fmt(length(unique(b$bed_id))),
    ' beds. Height describes stature, canopy breadth describes lateral spread, and primary branches and pumpkin laterals describe different forms of branching.</p>',
    report_table(coverage, "Table 8 · Plant architecture traits and sampling coverage", "architecture-coverage",
      note = "The same sampled plant can contribute to more than one trait. Amaranth and spider plant contribute height. Cowpea and Crotalaria had no applicable architecture measurements in these form sections."),
    '<p>All three seasonal questionnaires stored plant height, canopy breadth and primary branches under Seed. Jute mallow height and breadth refer to 50% flowering. ',
    'The crop descriptors specify maturity for amaranth height and for African nightshade height and breadth. The deployed forms give no separate timing instruction for the other stature, canopy or primary branch measurements.</p>',
    '<div class="arch-topic"><h3>Plant height across the five measured crop groups</h3>',
    '<figure id="architecture-height"><figcaption><b>Figure 7A · Plant height across sites and seasons</b><br>',
    'Each dot is the mean height of the sampled plants on one bed. The dark tick is the median of the bed means for that row. Open dots indicate one to nine plants. ',
    'Filled dots indicate ten. S1, S2 and S3 identify seasons. Small vertical offsets separate overlapping dots.</figcaption>',
    '<div class="arch-panels">', join(lapply(a$height_crops, function(crop)
      architecture_strip(height[height$species_group == crop, ], public_crop(crop), "Bed mean plant height (cm)", seq(0, 200, 50)))),
    '</div></figure></div>',
    '<p>From Season 2 to Season 3, the median bed mean for height fell at both sites for African nightshade, amaranth and spider plant. ',
    'It rose at both sites for the single Ethiopian kales entry. The entry profiles show how much variation sits behind these crop summaries.</p>',
    '<aside class="rule-note" id="architecture-height-depth"><p><b>Reading Season 1 amaranth height.</b> At Emmaloba, ',
    sum(shallow), ' of 39 beds had one to nine plants measured, including two beds with one plant. The questionnaires let the observer enter the number sampled. ',
    'Each bed contributes equally to the median. Emmaloba and Essunza were close using all beds (', leaf_number(depth[1, "Emmaloba"]),
    ' and ', leaf_number(depth[1, "Essunza"]), ' cm). With only beds that had ten plants, the corresponding medians were ',
    leaf_number(depth[2, "Emmaloba"]), ' and ', leaf_number(depth[2, "Essunza"]),
    ' cm. The second calculation changes which beds and entries contribute. The figure retains all measured beds.</p></aside>',
    '<aside class="rule-note" id="architecture-short-plant"><p><b>Reading the shortest recorded amaranth plant.</b> One ',
    esc(short$entry_name), ' plant at Essunza in Season 1, Block 3, was recorded at 4.30 cm. ',
    'The other nine ranged from ', leaf_number(min(short_others)), ' to ', leaf_number(max(short_others)), ' cm. The bed mean is ',
    leaf_number(mean(c(short_others, short$plant_height_cm))), ' cm for all ten and ',
    leaf_number(mean(short_others)), ' cm for the other nine. The full summary retains the recorded value.</p></aside>',
    '<p class="note">For Red stem jute mallow at Emmaloba in Season 1, Block 3, the retained heights give a bed mean of 95.48 cm. ',
    'The older stored summary of 185.66 cm is one of the <a href="#record-reconciliation">reconciled calculations</a>.</p>',
    architecture_site_contrasts(st), architecture_canopy(b, a$plants), architecture_nightshade(b, st), architecture_pumpkin(b, st),
    '<h3 id="architecture-profiles">Architecture profiles by entry and site-season</h3>',
    '<p class="screen-note">Expand a crop and entry for its height profile where measured and its six site-season summaries. Expand the bed table for plant counts, observed ranges and within-bed spread.</p>',
    '<p class="print-note note">The HTML catalogue includes site-season summaries and bed detail for all 31 entries with architecture measurements.</p>',
    join(atlas), '</section>')
}

reproductive_data <- function(d, design) {
  groups <- list(
    fruit_slq = list(
      crops = c("African Nightshade", "Ethiopian kales", "Jute mallow", "Spider plant"),
      entities = c("Fruit", "Silique", "Fruit", "Fruit/Silique block"),
      fields = c(Length = "fruit_slq_length_cm", Breadth = "fruit_slq_width_cm", Mass = "fruit_slq_mass_g",
        Ratio = "fruit_slq_length_width_ratio")),
    pod = list(crops = c("Cowpea", "Crotalaria", "Spider plant"), entities = rep("Pod", 3),
      fields = c(Length = "pod_length_cm", Breadth = "pod_width_cm", Ratio = "pod_length_width_ratio")),
    seed_bearing_unit = list(crops = "Pumpkin", entities = "Fruit",
      fields = c(Length = "fruit_length_cm", Breadth = "fruit_width_cm", Mass = "fruit_mass_g",
        Ratio = "fruit_length_width_ratio")),
    plant_reproductive = list(crops = c("African Nightshade", "Cowpea", "Crotalaria"),
      entities = c("Fruits per plant", "Pods per plant", "Pods per plant"),
      fields = c(Count = "reproductive_units_per_plant")),
    peduncle = list(crops = "Cowpea", entities = "Pods per peduncle", fields = c(Count = "pods_per_peduncle")))
  ids <- c("species_group", "entry_id", "entry_name", "season", "location", "block", "bed_id")
  metrics <- c(Length = "length (cm)", Breadth = "breadth (cm)", Mass = "mass at maturity (g)", Ratio = "length-to-breadth ratio")
  tables <- lapply(names(groups), function(group) {
    spec <- groups[[group]]
    s <- d[[paste0(group, "_samples")]]
    s <- s[s$species_group %in% spec$crops, ]
    b <- d[[paste0(group, "_summary")]]
    b <- b[b$species_group %in% spec$crops, ]
    expected <- design$beds$species_group %in% spec$crops
    if (group == "pod") expected <- expected & !(design$beds$species_group == "Spider plant" & design$beds$season == 1L)
    assert(!anyDuplicated(s$sample_id) && !anyDuplicated(b$bed_id) &&
      setequal(b$bed_id, design$beds$bed_id[expected]) && setequal(s$bed_id, b$bed_id),
      paste("Reproductive coverage differs from the frozen bed design:", group))
    if ("Ratio" %in% names(spec$fields)) {
      pair <- s[[spec$fields["Length"]]] / s[[spec$fields["Breadth"]]]
      assert(isTRUE(all.equal(pair, s[[spec$fields["Ratio"]]])), paste("Unpaired dimensions:", group))
    }
    out <- lapply(names(spec$fields), function(metric) {
      field <- spec$fields[[metric]]
      x <- s[[field]]
      assert(all(x > 0, na.rm = TRUE) && (metric != "Count" || all(x == floor(x), na.rm = TRUE)),
        paste("Invalid measured reproductive values:", field))
      by_bed <- split(x[!is.na(x)], s$bed_id[!is.na(x)])
      w <- b[match(names(by_bed), b$bed_id), ]
      stats <- vapply(by_bed, function(v) c(n = length(v), mean = mean(v), median = median(v),
        sd = stats::sd(v), min = min(v), max = max(v), iqr = if (length(v) > 1) stats::IQR(v) else NA_real_), numeric(7))
      columns <- paste0(field, "_", c("n_valid", "mean", "median", "sd", "min", "max", "iqr"))
      assert(isTRUE(all.equal(unname(t(stats)), unname(as.matrix(w[columns])))),
        paste("Reproductive bed statistics differ from the measured values:", field))
      organ <- spec$entities[match(w$species_group, spec$crops)]
      label <- if (metric == "Count") organ else paste(organ, metrics[metric])
      if (group == "seed_bearing_unit") label <- paste(label, "· Seed section")
      data.frame(w[ids], group = group, organ = organ, metric = metric, label = label,
        n = stats["n", ], value = stats["mean", ], median = stats["median", ], sd = stats["sd", ],
        low = stats["min", ], high = stats["max", ], iqr = stats["iqr", ], row.names = NULL)
    })
    do.call(rbind, out)
  })
  records <- do.call(rbind, tables)
  assert(nrow(records) == 1656L && length(unique(records$bed_id)) == 468L &&
    length(unique(records$entry_id)) == 26L, "C08 trait coverage differs from the freeze.")
  records
}

reproductive_descriptors <- function(d, p, design) {
  f <- field_descriptor_data(d, p, design, "fruit")
  z <- f$answers
  env <- site_calendar(design)
  labels <- c(fruit_set = "Fruit set score", fruit_shape = "Fruit shape", fruit_surface = "Fruit surface",
    fruit_lb_ratio = "Scored fruit length relative to breadth", fruit_curvature = "Fruit curvature",
    fruit_color = "Fruit colour", fruit_color_dist = "Fruit colour distribution",
    fruit_color_phy_ripe = "Fruit colour at physiological ripeness", fruit_flavor = "Recorded fruit flavour",
    silique_shattering = "Silique shattering", silique_color = "Silique colour before drying",
    pod_color = "Fresh pod colour", pod_shattering = "Pod shattering")
  assert(setequal(names(labels), names(f$labels)) && nrow(z) == 1044L,
    "Reproductive descriptor inventory differs from the freeze.")
  shape_other <- d$field_question_status[d$field_question_status$question == "os_fruit_shape", ]
  assert(nrow(shape_other) == nrow(design$beds) &&
    all(shape_other$status %in% c("structural_not_applicable", "stage_not_applicable")),
    "Review any applicable Other fruit shape specifications before reporting.")
  crops <- unique(design$entries$species_group)
  crops <- crops[crops %in% z$species_group]
  summary <- do.call(rbind, lapply(crops, function(crop) {
    y <- z[z$species_group == crop, ]
    do.call(rbind, lapply(unique(y$question), function(q) {
      w <- y[y$question == q, ]
      counts <- sort(table(w$state), decreasing = TRUE)
      data.frame(Crop = public_crop(crop), Descriptor = labels[[q]], "Beds with an answer" = nrow(w),
        "Recorded responses (number of beds)" = paste(paste0(names(counts), " (", as.integer(counts), ")"), collapse = " · "),
        check.names = FALSE)
    }))
  }))
  atlas <- lapply(seq_along(crops), function(i) {
    crop <- crops[i]
    y <- z[z$species_group == crop, ]
    questions <- unique(y$question)
    disclosure(paste(public_crop(crop), "·", length(questions), if (length(questions) == 1L) "descriptor" else "descriptors"),
      lapply(seq_along(questions), function(j) {
        q <- questions[j]
        w <- y[y$question == q, ]
        prefix <- paste0("reproductive-options-", i, "-", j)
        graphic <- if (q == "fruit_set") '<p class="note"><a href="#pumpkin-fruit-set">Figure 8A shows the fruit set scores.</a></p>' else
          descriptor_mosaic(w, labels[[q]], crop, env)
        multi <- q %in% f$multi
        disclosure(labels[[q]], c(graphic,
          descriptor_frequency(w, labels[[q]], crop, env, f$options, prefix, if (multi) "multi" else "single"),
          if (multi) descriptor_frequency(w, labels[[q]], crop, env, f$options, paste0(prefix, "-sets"), "sets")))
      }))
  })
  pumpkin <- z[z$question == "fruit_set", ]
  sets <- with(pumpkin, table(entry_name, state))
  surface <- z[z$question == "fruit_surface", ]
  assert(all(surface$state == "Ridged"), "Review the pumpkin fruit surface summary.")
  ripe <- z[z$question == "fruit_color_phy_ripe", ]
  first <- ripe$state[ripe$season == 1L]
  assert(all(first == "Mixture") && !any(c("Purple", "Purple-Green") %in%
    f$options[[key("African Nightshade", "fruit_color_phy_ripe", 1L)]]),
    "Review the physiological-ripeness colour comparison.")
  paste0('<h3 id="reproductive-descriptors">Recorded fruit, pod and silique descriptors</h3>',
    '<p>Table 9 covers all ', fmt(nrow(z)), ' responses from the seven crops assessed in the Fruit section. ',
    'The full profiles show every offered choice and the observed response of each bed. No fruit shape response triggered an Other description.</p>',
    report_table(summary, "Table 9 · Reproductive descriptors and recorded responses by crop", "reproductive-descriptor-summary",
      note = "Parentheses show bed counts. A plus sign joins colours selected together on one bed. For ripe nightshade fruit colour, see the seasonal choice note below."),
    '<aside class="rule-note" id="ripe-colour-basis"><p><b>Reading nightshade colour at physiological ripeness.</b> All ',
    length(first), ' Season 1 beds recorded Mixture. Purple and Purple-Green became available in Season 2 and account for the ',
    sum(ripe$season > 1L), ' later responses. The observed categories reflect different choice lists. Mixture remains the recorded Season 1 response.</p></aside>',
    '<div class="repro-topic"><h3>Pumpkin fruit set varied even though every bed had ridged fruit</h3>',
    '<p>The fruit set question records a score of Poor, Medium or Good. Pumpkin C recorded Poor on ', sets["Pumpkin C", "Poor"],
    ' of 18 beds and Pumpkin B on ', sets["Pumpkin B", "Poor"],
    ' of 18. Figure 8A shows all five entries across both sites and all three seasons.</p>',
    descriptor_mosaic(pumpkin, labels[["fruit_set"]], "Pumpkin", env, anchor = "pumpkin-fruit-set", number = "8A"),
    '</div><div id="reproductive-descriptor-profiles">',
    '<p class="screen-note">Expand a crop to see every descriptor chart, including fruit shape, surface, colour and shattering where recorded.</p>',
    '<p class="print-note note">The HTML catalogue provides all crop descriptor charts, exact frequencies and measured profiles for all 26 entries.</p>',
    join(atlas), '</div>')
}

reproductive_coverage <- function(b) {
  base <- b[b$metric %in% c("Length", "Count"), ]
  rows <- split(base, key(base$species_group, base$group))
  overview <- do.call(rbind, lapply(rows, function(w) {
    scope <- unique(b$metric[b$species_group == w$species_group[1] & b$group == w$group[1]])
    traits <- c(Length = "length", Breadth = "breadth", Mass = "mass at maturity", Ratio = "paired ratio")
    coverage <- vapply(1:3, function(s) {
      z <- w[w$season == s, ]
      if (nrow(z)) paste(nrow(z), "beds ·", fmt(sum(z$n)), "samples") else "Not requested"
    }, "")
    data.frame(Crop = public_crop(w$species_group[1]), "Recorded measure" = if (w$metric[1] == "Count") w$organ[1] else
      paste0(w$organ[1], " · ", paste(unname(traits[scope]), collapse = ", ")),
      "Form section" = if (w$group[1] == "seed_bearing_unit") "Seed" else "Fruit",
      "Season 1" = coverage[1], "Season 2" = coverage[2], "Season 3" = coverage[3], check.names = FALSE)
  }))
  report_table(overview, "Table 10 · Reproductive measurements and sampling by crop and season", "reproductive-measurement-coverage",
    note = "A sample is a measured fruit, pod, silique, plant or peduncle, as indicated. A sample can contribute more than one trait. Beds may appear in more than one row.")
}

reproductive_ticks <- function(v) pretty(c(0, max(v) * 1.01), n = 4)

reproductive_geometry <- function(b, d) {
  length <- b[b$metric == "Length", ]
  axis <- function(metric) if (metric == "Breadth") "Bed mean breadth (cm)" else "Bed mean mass at maturity (g)"
  palette <- c("#266f5f", "#a8601e", "#7560a0")
  panels <- function(metric) {
    w <- b[b$metric == metric, ]
    i <- match(key(w$bed_id, w$group), key(length$bed_id, length$group))
    assert(!anyNA(i) && all(w$n == length$n[i]), "Reproductive dimensions have unequal sample support.")
    w$x <- w$value
    w$y <- length$value[i]
    w$shape <- ifelse(w$location == "Emmaloba", "circle", "diamond")
    w$context <- paste("Season", w$season, "·", w$location, "· Block", w$block)
    join(lapply(split(w, w$species_group), function(z)
      architecture_plane(z, paste(public_crop(z$species_group[1]), "·", z$organ[1]),
        list(x = axis(metric), y = "Bed mean length (cm)"),
        list(x = reproductive_ticks(z$x), y = reproductive_ticks(z$y)), palette[z$season], equal = metric == "Breadth")))
  }
  legend <- paste0('<div class="leaf-key"><span>● Emmaloba</span><span>◆ Essunza</span>',
    '<span><b style="color:#266f5f">●</b> Season 1</span><span><b style="color:#a8601e">●</b> Season 2</span>',
    '<span><b style="color:#7560a0">●</b> Season 3</span></div>')
  fruit <- d$fruit_slq_samples[d$fruit_slq_samples$species_group == "African Nightshade", ]
  ratios <- b[b$metric == "Ratio" & b$species_group == "African Nightshade", ]
  crotalaria <- b[b$metric == "Breadth" & b$species_group == "Crotalaria", ]
  narrow <- crotalaria$entry_name %in% c("Milulu", "Crotalaria lanceolata GBK 054123M1")
  gap <- c(max(crotalaria$value[narrow]), min(crotalaria$value[!narrow]))
  assert(diff(gap) > 0, "Review the separation between the two Crotalaria breadth groups.")
  assert(all(d$field_units$fruit_lb_ratio[d$field_units$species_group == "African Nightshade"] == "Broader than long"),
    "Review the scored and measured nightshade proportions.")
  paste0('<div class="repro-topic"><h3>Paired length and breadth describe shape within each crop</h3>',
    '<figure id="reproductive-geometry"><figcaption><b>Figure 8B · Paired reproductive dimensions by crop and bed</b><br>',
    'All six crops with paired measurements are shown. Each point is one bed. Length and breadth are averaged over the same sampled organs on that bed. ',
    reference_line_key("Equal length and breadth (1:1)."),
    ' The line uses equal centimetre values on both axes. Points above it have greater mean length than breadth, and points below have greater mean breadth. ',
    'The scales vary by crop, so the line can look steeper or flatter. ',
    'Spider plant uses the dedicated Pod block in Seasons 2 and 3. Pumpkin dimensions come from the Seed section.</figcaption>',
    legend, '<div class="arch-panels arch-three">', panels("Breadth"), '</div></figure>',
    '<p>Crotalaria shows two distinct breadth bands across the 72 beds. The widest bed mean for Milulu or <i>Crotalaria lanceolata</i> GBK 054123M1 was ',
    leaf_number(gap[1]), ' cm. The narrowest for Mioma or <i>Crotalaria ochroleuca</i> GBK 054083M1 was ',
    leaf_number(gap[2]), ' cm.</p>',
    '<p class="note">Pod breadth is reported in centimetres using the confirmed field unit. The source question label lists millimetres.</p></div>',
    '<aside class="rule-note"><p><b>Nightshade proportions on two observation scales.</b> All ', nrow(ratios),
    ' beds were scored “Broader than long”. The mean of individual fruit length-to-breadth ratios was below 1 on ',
    sum(ratios$value < 1), ' beds. Among ', fmt(nrow(fruit)), ' individually measured fruits, ',
    sum(fruit$fruit_slq_length_cm > fruit$fruit_slq_width_cm), ' were longer than broad and ',
    sum(fruit$fruit_slq_length_cm == fruit$fruit_slq_width_cm),
    ' had equal dimensions. The scored bed descriptor and the paired fruit measurements describe different observation scales.</p></aside>',
    '<div class="repro-topic"><h3>Fruit length and mass at maturity</h3>',
    '<figure id="reproductive-mass"><figcaption><b>Figure 8C · Paired fruit length and mass across beds</b><br>',
    'All three crops with fruit mass are shown. Each point is one bed, with both means calculated from the same sampled fruits within its recording block. ',
    'Nightshade and jute mallow measurements come from the Fruit section. Pumpkin measurements come from the Seed section. The mass question specifies maturity. Scales vary by crop.</figcaption>',
    legend, '<div class="arch-panels arch-three">', panels("Mass"), '</div></figure></div>')
}

reproductive_spider <- function(b, d) {
  w <- b[b$metric == "Length" & b$species_group == "Spider plant", ]
  x <- d$fruit_slq_samples[d$fruit_slq_samples$species_group == "Spider plant", ]
  y <- d$pod_samples[d$pod_samples$species_group == "Spider plant", ]
  short <- w[w$group == "fruit_slq" & w$season == 2L, ]
  assert(sum(short$n == 1L & short$value == 1) == 16L &&
    sum(x$fruit_slq_length_cm == 1 & x$season == 3L) == 8L &&
    sum(y$pod_length_cm == 1) == 1L, "Review the spider plant source-pattern note.")
  paste0('<div class="repro-topic"><h3>Spider plant length was recorded in two distinct sampling blocks</h3>',
    '<figure id="spider-reproductive-length"><figcaption><b>Figure 8D · Spider plant lengths by recording block, site and season</b><br>',
    'Each dot is a bed mean. Open dots represent fewer than ten measured organs. The dark tick marks the median of the bed means in that row. ',
    'S1, S2 and S3 identify seasons. The panels share one scale. Equal values may overlap. The dedicated Pod block began in Season 2.</figcaption><div class="arch-panels">',
    architecture_strip(w[w$group == "fruit_slq", ], "Fruit/Silique block", "Bed mean length (cm)",
      seq(0, 20, 5), sample_label = "measured organs"),
    architecture_strip(w[w$group == "pod", ], "Dedicated Pod block", "Bed mean pod length (cm)",
      seq(0, 20, 5), sample_label = "measured pods", empty_label = "Pod block not requested"),
    '</div></figure></div>',
    '<aside class="rule-note" id="spider-length-source-note"><p><b>Reading the repeated 1.00 cm lengths.</b> In Season 2, ',
    '16 of the 18 spider plant beds had just one record in the Fruit/Silique block, all 1.00 cm. The other two beds had ten records each. ',
    'In Season 3, eight of 30 lengths in that block were 1.00 cm. The dedicated Pod block contains one 1.00 cm length among 351 samples, for Red stem at Essunza in Season 2, Block 3. ',
    'The source readings are retained and the reason for the cluster remains open. The general Fruit/Silique question does not specify which organ was sampled for spider plant. ',
    'That series is labelled by its recording block.</p></aside>')
}

reproductive_counts <- function(b) {
  counts <- b[b$metric == "Count", ]
  plots <- lapply(split(counts, key(counts$species_group, counts$group)), function(z) {
    title <- paste(public_crop(z$species_group[1]), "·", z$organ[1])
    architecture_strip(z, title, paste("Bed mean", tolower(z$organ[1])), reproductive_ticks(z$value),
      sample_label = if (z$group[1] == "peduncle") "sampled peduncles" else "sampled plants", mark_below = 0L)
  })
  cowpea <- b[b$species_group == "Cowpea" & b$metric %in% c("Count", "Length"), ]
  k <- aggregate(value ~ entry_name + label, cowpea, median)
  k <- reshape(k, idvar = "entry_name", timevar = "label", direction = "wide")
  detail <- data.frame(Entry = k$entry_name, "Pods per plant" = leaf_number(k[["value.Pods per plant"]]),
    "Pods per peduncle" = leaf_number(k[["value.Pods per peduncle"]]),
    "Pod length (cm)" = leaf_number(k[["value.Pod length (cm)"]]), check.names = FALSE)
  paste0('<div class="repro-topic"><h3>Reproductive counts depend on the sampling unit</h3>',
    '<p>For cowpea, Elanda had the highest median bed mean for pods per sampled plant, while Wakamba had the longest median bed mean pod length. ',
    'The plant, pod and peduncle samples each describe a different part of reproductive performance.</p>',
    report_table(detail, "Cowpea counts and pod length by entry", "cowpea-count-length",
      note = "Each cell is the median of 18 equally weighted bed means. Counts and dimensions come from distinct sampling blocks."),
    '<figure id="reproductive-counts"><figcaption><b>Figure 8E · Counts per sampled plant or peduncle</b><br>',
    'Each dot is one bed mean. The dark tick marks the median of the bed means in that row. S1, S2 and S3 identify seasons. ',
    'Each nightshade bed contributes three plants. Other beds contribute ten plants or peduncles. All measured count series are shown on their own scales.</figcaption>',
    '<div class="arch-panels">', join(plots), '</div></figure></div>',
    '<p class="note">Counts describe the sampled units. For example, the confirmed count of 481 Crotalaria pods describes one sampled plant, while each point in the figure represents the mean of its bed’s sampled plants.</p>')
}

reproductive_entry <- function(b, scales) {
  label <- paste(esc(b$entry_name[1]), paste0("(", esc(public_crop(b$species_group[1])), ")"))
  b <- b[order(b$label, b$season, b$location, b$block), ]
  split_rows <- split(b, key(b$label, b$season, b$location))
  setting <- do.call(rbind, lapply(split_rows, function(z) {
    data.frame(Trait = z$label[1], Season = z$season[1], Site = z$location[1], Beds = nrow(z),
      Samples = sum(z$n), "Median of bed means" = leaf_number(median(z$value)), check.names = FALSE)
  }))
  numbers <- function(x) ifelse(is.na(x), "—", leaf_number(x))
  detail <- data.frame(Trait = b$label, Season = b$season, Site = b$location, Block = b$block,
    Samples = b$n, Mean = numbers(b$value), Median = numbers(b$median),
    "Sample SD" = numbers(b$sd), Minimum = numbers(b$low), Maximum = numbers(b$high),
    "Within-bed IQR" = numbers(b$iqr), check.names = FALSE)
  axes <- c(Length = "Bed mean length (cm)", Breadth = "Bed mean breadth (cm)", Mass = "Bed mean mass (g)",
    Ratio = "Bed mean length-to-breadth ratio", Count = "Bed mean count per sampled unit")
  plots <- lapply(split(b, b$label), function(z)
    architecture_strip(z, z$label[1], axes[[z$metric[1]]], scales[[z$label[1]]],
      sample_label = "sampled units", mark_below = 0L))
  c(report_table(setting, paste(label, "· Reproductive measurements by site and season"),
      note = "Each median uses the three bed means in that site and season. The count is the number of sampled units across the three beds."),
    disclosure("Plots of all measured traits by bed", c(
      '<p class="note">Each dot is a bed mean. The dark tick is the median of the three bed means for that row. S1, S2 and S3 identify seasons. Entries within a crop share the same scale for each trait.</p>',
      '<div class="arch-panels">', join(plots), '</div>')),
    disclosure("Bed means, sample counts and spread",
      report_table(detail, paste(label, "· Reproductive measurements by bed"),
        note = paste("SD is the sample standard deviation. IQR is the interquartile range. A dash marks spread unavailable with one sample.",
          if ("Ratio" %in% b$metric) "Ratios use paired organ measurements before averaging within a bed." else ""))))
}

reproductive_section <- function(d, p, design) {
  b <- reproductive_data(d, design)
  atlas <- lapply(unique(b$species_group), function(crop) {
    w <- b[b$species_group == crop, ]
    entries <- unique(w$entry_id)
    scales <- lapply(split(w$value, w$label), reproductive_ticks)
    disclosure(paste(public_crop(crop), "·", length(entries), if (length(entries) == 1L) "entry" else "entries"),
      lapply(entries, function(id) {
        z <- w[w$entry_id == id, ]
        disclosure(z$entry_name[1], reproductive_entry(z, scales))
      }))
  })
  paste0('<section id="reproductive-phenotype"><span class="tag">08 · Reproductive phenotype</span>',
    '<h2>How did fruits, pods and siliques vary?</h2>',
    '<p class="lede">The reproductive profiles cover ', length(unique(b$entry_id)), ' entries on ',
    fmt(length(unique(b$bed_id))), ' beds. Fruit, pod and silique traits describe the organs sampled. ',
    'Fruit set and shattering describe recorded categories on beds. Counts per plant and per peduncle describe the sampled units.</p>',
    '<p>The Fruit section covered seven crops. Amaranth’s reproductive records concern inflorescences and seeds. ',
    'Pumpkin fruit dimensions and maturity mass were collected with the fruits sampled in the Seed section.</p>',
    reproductive_descriptors(d, p, design),
    '<h3 id="reproductive-measurements">Measured dimensions, mass and counts</h3>',
    reproductive_coverage(b),
    reproductive_geometry(b, d), reproductive_spider(b, d), reproductive_counts(b),
    '<h3 id="reproductive-profiles" class="screen-note">Measured reproductive traits by entry and site-season</h3>',
    '<p class="screen-note">Expand a crop and entry for its site-season summaries, bed plots and exact counts, means, medians and spread. ',
    'Spider plant’s dedicated pod table starts in Season 2. Its Fruit/Silique block has lengths in all three seasons.</p>',
    join(atlas), '</section>')
}

seed_data <- function(d, design) {
  units <- d$seed_bearing_unit_samples
  counts <- d$seed_bearing_unit_summary
  mass <- design$beds
  fruit <- units[units$species_group == "Pumpkin", ]
  direct <- d$seed_fruit_summary
  direct <- direct[match(fruit$sample_id, direct$parent_fruit_id), ]
  seeds <- d$seed_samples
  seed_beds <- d$seed_summary
  assert(nrow(units) == 1170L && nrow(counts) == 180L && nrow(fruit) == 270L &&
    nrow(seeds) == 1800L && nrow(seed_beds) == 90L && nrow(mass) == 702L &&
    !anyDuplicated(units$sample_id) && !anyDuplicated(counts$bed_id) && !anyDuplicated(seeds$sample_id) &&
    !anyDuplicated(seed_beds$bed_id) && !anyDuplicated(d$seed_fruit_summary$parent_fruit_id) &&
    identical(fruit$bed_id, direct$bed_id) && setequal(seeds$parent_fruit_id, fruit$sample_id[fruit$season > 1L]),
    "Seed counts and pumpkin fruit-to-seed keys must match the frozen design.")
  expected <- c("Crotalaria", "Ethiopian kales", "Pumpkin")
  k <- match(seeds$parent_fruit_id, fruit$sample_id)
  assert(all(units$seeds_per_reproductive_unit > 0 & units$seeds_per_reproductive_unit == floor(units$seeds_per_reproductive_unit)) &&
    setequal(counts$bed_id, mass$bed_id[mass$species_group %in% expected]) &&
    setequal(fruit$bed_id, seed_beds$bed_id) && all(seeds$bed_id == fruit$bed_id[k]) &&
    all(seeds$season == fruit$season[k]) && all(mass$seed_wt_1000 > 0) &&
    isTRUE(all.equal(1000 / mass$seed_wt_1000, mass$seeds_per_g)) &&
    isTRUE(all.equal(1000 * fruit$seeds_per_reproductive_unit / fruit$fruit_mass_g, fruit$seeds_per_kg_fruit)),
    "Review the positive denominators and source joins in the seed data.")
  first <- fruit$season == 1L
  assert(sum(first) == 90L &&
    all(direct$measurement_basis[first] == "direct_value_per_sampled_fruit") &&
    all(direct$measurement_basis[!first] == "individual_seeds_within_sampled_fruit") &&
    all(tabulate(match(fruit$bed_id, seed_beds$bed_id), nrow(seed_beds)) == 3L),
    "Pumpkin seed measurement basis differs from the freeze.")
  traits <- c(Length = "seed_length_cm", Breadth = "seed_width_cm", "Length-to-breadth ratio" = "seed_length_width_ratio")
  assert(all(seeds$seed_length_cm > 0 & seeds$seed_width_cm > 0) &&
    isTRUE(all.equal(seeds$seed_length_cm / seeds$seed_width_cm, seeds$seed_length_width_ratio)) &&
    isTRUE(all.equal(direct$seed_length_cm_mean[first] / direct$seed_width_cm_mean[first],
      direct$seed_length_width_ratio_mean[first])), "Seed proportions require paired positive dimensions.")
  for (v in traits) {
    x <- split(seeds[[v]], factor(seeds$parent_fruit_id, levels = fruit$sample_id[!first]))
    stats <- t(vapply(x, function(y) c(n_valid = length(y), mean = mean(y), median = median(y),
      sd = stats::sd(y), iqr = stats::IQR(y), min = min(y), max = max(y)), numeric(7)))
    cols <- paste0(v, "_", colnames(stats))
    assert(all(stats[, "n_valid"] == 10L) && isTRUE(all.equal(unname(stats), unname(as.matrix(direct[!first, cols])))) &&
      all(is.na(as.matrix(direct[first, setdiff(cols, paste0(v, "_mean"))]))),
      paste("Pumpkin fruit-level seed summaries differ:", v))
    means <- tapply(direct[[paste0(v, "_mean")]], direct$bed_id, mean)
    assert(isTRUE(all.equal(as.vector(means[seed_beds$bed_id]), seed_beds[[paste0(v, "_mean")]])) &&
      all(seed_beds[[paste0(v, "_n_valid")]] == 3L),
      paste("Pumpkin bed means must weight three fruits equally:", v))
  }
  n <- tapply(units$seeds_per_reproductive_unit, units$bed_id, length)
  m <- tapply(units$seeds_per_reproductive_unit, units$bed_id, mean)
  assert(all(unname(n[counts$bed_id]) == counts$seeds_per_reproductive_unit_n_valid) &&
    isTRUE(all.equal(as.vector(m[counts$bed_id]), counts$seeds_per_reproductive_unit_mean)),
    "Seed-bearing unit counts do not reproduce their bed means.")
  list(units = units, counts = counts, fruit = fruit, fruit_seed = direct, seed_beds = seed_beds,
    seeds = seeds, mass = mass, traits = traits)
}

seed_site_key <- function() '<div class="leaf-key"><span>● Emmaloba</span><span>◆ Essunza</span></div>'

seed_counts_and_fruit <- function(a) {
  b <- a$counts
  entities <- c(Crotalaria = "pod", "Ethiopian kales" = "silique", Pumpkin = "fruit")
  groups <- split(b, b$species_group)
  coverage <- do.call(rbind, lapply(groups, function(z) {
    crop <- z$species_group[1]
    data.frame(Crop = public_crop(crop), "Counted organ" = entities[[crop]], Beds = nrow(z),
      "Organs counted in each season" = sum(z$seeds_per_reproductive_unit_n_valid[z$season == 1L]),
      "Organs per bed" = unique(z$seeds_per_reproductive_unit_n_valid),
      "Median bed mean seed count" = leaf_number(median(z$seeds_per_reproductive_unit_mean)), check.names = FALSE)
  }))
  fruit <- a$fruit
  fruit$x <- fruit$fruit_mass_g / 1000
  fruit$y <- fruit$seeds_per_reproductive_unit
  fruit$shape <- ifelse(fruit$location == "Emmaloba", "circle", "diamond")
  fruit$context <- paste("Season", fruit$season, "·", fruit$location, "· Block", fruit$block, "· Fruit", fruit$sample_position)
  low <- fruit[which.min(fruit$y), ]
  bed <- fruit[fruit$bed_id == low$bed_id, ]
  assert(low$y == 10L && low$season == 3L && low$location == "Essunza" && low$block == 3L &&
    low$sample_position == 1L && sum(fruit$y < 200) == 1L, "Review the low pumpkin seed-count note.")
  panels <- lapply(1:3, function(s) {
    z <- fruit[fruit$season == s, ]
    architecture_plane(z, paste("Season", s), list(x = "Whole fruit mass at maturity (kg)", y = "Seeds counted per fruit"),
      list(x = reproductive_ticks(fruit$x), y = reproductive_ticks(fruit$y)),
      rep(c("#266f5f", "#a8601e", "#7560a0")[s], nrow(z)))
  })
  crot <- b[b$species_group == "Crotalaria", ]
  crot_count <- with(crot, tapply(seeds_per_reproductive_unit_mean, entry_name, median))
  paste0('<h3>Seed counts per sampled pod, silique or fruit</h3>',
    report_table(coverage, "Table 11 · Seed counts and sampling support by crop", "seed-count-coverage",
      note = "The median is calculated from equally weighted bed means. All three seasons are included."),
    '<figure id="seed-bearing-counts"><figcaption><b>Figure 9A · Seeds counted per sampled organ</b><br>',
    'Each point is one bed mean. The dark tick is the median of the bed means for the row. S1, S2 and S3 identify seasons. ',
    'Scales vary because the panels describe different organs.</figcaption><div class="arch-panels arch-three">',
    join(lapply(groups, function(z) {
      crop <- z$species_group[1]
      z$value <- z$seeds_per_reproductive_unit_mean
      z$n <- z$seeds_per_reproductive_unit_n_valid
      architecture_strip(z, paste(public_crop(crop), "·", entities[[crop]]),
        paste("Bed mean seeds per", entities[[crop]]), reproductive_ticks(z$value),
        sample_label = "sampled organs", mark_below = 0L)
    })), '</div></figure>',
    '<p>The four Crotalaria entries had median bed means of ', leaf_number(min(crot_count)), ' to ',
    leaf_number(max(crot_count)), ' seeds per sampled pod. <a href="#reproductive-geometry">Figure 8B</a> shows two distinct pod-breadth bands for the same entries, from a separate set of sampled pods.</p>',
    '<div class="repro-topic"><h3>Pumpkin fruit mass and seed count measured on the same fruit</h3>',
    '<figure id="pumpkin-fruit-seed-count"><figcaption><b>Figure 9B · Whole fruit mass and seeds counted in pumpkin</b><br>',
    'Each point is one sampled fruit with a maturity mass and a seed count from the Seed section. Each season shows 90 fruits across both sites. ',
    'Axes are shared across seasons. Three fruits were sampled per bed.</figcaption>', seed_site_key(),
    '<div class="arch-panels arch-three">', join(panels), '</div></figure>',
    '<aside class="rule-note" id="pumpkin-low-seed-count"><p><b>Reading the fruit with 10 recorded seeds.</b> One fruit from ',
    esc(low$entry_name), ' at Essunza in Season 3, Block 3, weighed ', leaf_number(low$x),
    ' kg and had 10 seeds recorded in the fruit-count field. The other 269 counts were at least ',
    min(fruit$y[fruit$sample_id != low$sample_id]), '. Its bed mean is ', leaf_number(mean(bed$y)),
    ' seeds per fruit with all three fruits and ', leaf_number(mean(bed$y[bed$sample_id != low$sample_id])),
    ' for the other two. The same record separately declares ten seeds for dimension measurements. The fruit count is retained as recorded and its field explanation remains open.</p></aside></div>')
}

pumpkin_seed_dimensions <- function(a) {
  z <- a$fruit_seed
  z$x <- z$seed_width_cm_mean
  z$y <- z$seed_length_cm_mean
  z$shape <- ifelse(z$location == "Emmaloba", "circle", "diamond")
  z$context <- paste("Season", z$season, "·", z$location, "· Block", z$block, "· Fruit", a$fruit$sample_position)
  pal <- c("#266f5f", "#a8601e", "#7560a0")
  panels <- function(w, ticks, axis, headings, seasons) {
    join(lapply(seasons, function(s) {
      q <- w[w$season == s, ]
      architecture_plane(q, headings[s], axis, ticks, rep(pal[s], nrow(q)), equal = TRUE)
    }))
  }
  basis <- data.frame(Season = 1:3, Beds = c(30,30,30), Fruits = c(90,90,90),
    "Seed dimension records per fruit" = c("One reported pair", "Ten measured seeds", "Ten measured seeds"),
    "Summary for each bed" = c("Mean of three reported pairs", "Mean of three fruit means", "Mean of three fruit means"),
    "Within-fruit spread" = c("Unavailable", "From ten seeds per fruit", "From ten seeds per fruit"), check.names = FALSE)
  ticks <- list(x = reproductive_ticks(z$x), y = reproductive_ticks(z$y))
  spread <- z[z$season > 1L, ]
  spread$x <- spread$seed_width_cm_iqr
  spread$y <- spread$seed_length_cm_iqr
  widths <- with(a$seed_beds, tapply(seed_width_cm_mean, season, median))
  lens <- with(a$seed_beds, tapply(seed_length_cm_mean, season, median))
  paste0('<figure id="pumpkin-seed-hierarchy"><figcaption><b>How the pumpkin seed records link together</b><br>',
    'The arrows show which observations belong together. Bed means give the three fruits equal weight.</figcaption>',
    '<div class="seed-hierarchy"><div class="arch-panel"><b>Field bed</b><small>30 beds in each season</small></div>',
    '<span class="seed-step" aria-hidden="true">→</span>',
    '<div class="arch-panel"><b>Sampled fruit</b><small>Three fruits per bed. Each has its own seed count.</small></div>',
    '<span class="seed-step" aria-hidden="true">→</span>',
    '<div class="arch-panel"><b>Seed dimensions within a fruit</b><small>Season 1 · One reported pair per fruit</small>',
    '<small>Seasons 2 and 3 · Ten measured seeds per fruit</small></div></div></figure>',
    '<div class="repro-topic"><h3 id="pumpkin-seed-dimensions">Pumpkin seed dimensions and the fruit sampling hierarchy</h3>',
    report_table(basis, "Table 11A · How pumpkin seed dimensions were recorded", "pumpkin-seed-basis",
      note = "Both dimensions are in centimetres under the confirmed field unit. The seasonal source labels say millimetres. Each bed summary weights its three fruits equally."),
    '<figure id="pumpkin-seed-geometry"><figcaption><b>Figure 9C · Pumpkin seed dimensions by sampled fruit and season</b><br>',
    'Each point is one fruit. Season 1 shows the reported dimension pair. Seasons 2 and 3 show the mean length and breadth of ten seeds from the same fruit. ',
    'Axes are shared. ', reference_line_key("Equal length and breadth (1:1)."),
    ' The dashed reference joins equal centimetre values. Points above it are longer than broad.</figcaption>',
    seed_site_key(), '<div class="arch-panels arch-three">',
    panels(z, ticks, list(x = "Seed breadth (cm)", y = "Seed length (cm)"),
      c("Season 1 · Reported pair", "Season 2 · Fruit mean", "Season 3 · Fruit mean"), 1:3),
    '</div></figure></div>',
    '<p>With the same ten-seed sampling in both seasons, the median bed mean breadth was ', leaf_number(widths[2]),
    ' cm in Season 2 and ', leaf_number(widths[3]), ' cm in Season 3. The corresponding lengths were ',
    leaf_number(lens[2]), ' and ', leaf_number(lens[3]), ' cm. Each seasonal median uses 30 beds.</p>',
    disclosure("Within-fruit variation in all 180 fruits with individual seed measurements", c(
      '<figure id="pumpkin-within-fruit"><figcaption><b>Figure 9D · Spread of pumpkin seed dimensions within fruits</b><br>',
      'Each point is one fruit with ten measured seeds. The interquartile range is the 75th percentile minus the 25th percentile within that fruit. ',
      'Season 1 has one reported pair per fruit, so within-fruit spread is unavailable. ',
      reference_line_key("Equal spread in length and breadth."),
      ' Points above the line have a larger interquartile range for length.</figcaption>',
      seed_site_key(), '<div class="arch-panels">',
      panels(spread, list(x = seq(0, .5, .1), y = seq(0, .5, .1)),
        list(x = "Seed breadth IQR (cm)", y = "Seed length IQR (cm)"),
        c("", "Season 2 · 90 fruits", "Season 3 · 90 fruits"), 2:3),
      '</div></figure>')))
}

seed_descriptor_section <- function(d, p, design) {
  env <- site_calendar(design)
  seed <- field_descriptor_data(d, p, design, "seed")
  post <- field_descriptor_data(d, p, design, "post_harvest")
  a <- rbind(seed$answers, post$answers)
  options <- c(seed$options, post$options)
  labels <- c(seed_shattering = "Seed shattering score", seed_shape = "Seed shape", eye_color = "Cowpea seed eye colour",
    fruit_rib_shape = "Fruit rib shape in cross-section", flesh_color = "Flesh colour", flesh_moisture = "Recorded flesh moisture",
    flesh_flavor = "Recorded flesh flavour", flesh_texture = "Recorded flesh texture", seed_color = "Seed colour",
    seed_size = "Scored seed size (mm categories)")
  assert(setequal(unique(a$question), names(labels)) && nrow(a) == 1566L, "Review the seed descriptor inventory.")
  domains <- split(a, key(a$species_group, a$question))
  summary <- do.call(rbind, lapply(domains, function(z) {
    counts <- sort(table(z$state), decreasing = TRUE)
    data.frame(Crop = public_crop(z$species_group[1]), Descriptor = labels[[z$question[1]]],
      "Beds with an answer" = nrow(z), "Recorded responses (number of beds)" =
        paste(paste0(names(counts), " (", as.integer(counts), ")"), collapse = " · "), check.names = FALSE)
  }))
  by_crop <- split(a, a$species_group)
  profile <- lapply(seq_along(by_crop), function(i) {
    z <- by_crop[[i]]
    crop <- z$species_group[1]
    qs <- unique(z$question)
    disclosure(paste(public_crop(crop), "· Seed and associated descriptors"),
      lapply(seq_along(qs), function(j) {
        q <- qs[j]
        w <- z[z$question == q, ]
        id <- paste0("seed-options-", i, "-", j)
        graphic <- if (crop == "Cowpea" && q == "seed_color")
          '<p class="note"><a href="#cowpea-seed-colour">Figure 9F shows the cowpea seed colours.</a></p>' else
            descriptor_mosaic(w, labels[[q]], crop, env)
        disclosure(labels[[q]], c(graphic,
          descriptor_frequency(w, labels[[q]], crop, env, options, id, if (q == "seed_color") "multi" else "single"),
          if (q == "seed_color") descriptor_frequency(w, labels[[q]], crop, env, options, paste0(id, "-sets"), "sets")))
      }))
  })
  eye <- a[a$question == "eye_color", ]
  coat <- a[a$question == "seed_color" & a$species_group == "Cowpea", ]
  shattering <- a[a$question == "seed_shattering", ]
  repeated <- with(shattering, table(entry_name, state))
  assert(!"Cream-white" %in% options[[key("Cowpea", "eye_color", 1L)]] &&
    all(eye$state[eye$season == 1L] == "Eye absent") && all(eye$state[eye$season > 1L] == "Cream-white"),
    "Review the cowpea eye-colour availability note.")
  paste0('<h3 id="seed-identity">Seed identity and pumpkin flesh descriptors</h3>',
    '<p>All eight crops contributed seed colours. The kale and pumpkin question refers to primary seed coat colour. ',
    'The nightshade seed-size question uses categories, and the pumpkin flesh responses are descriptive scores.</p>',
    report_table(summary, "Table 12 · Seed and associated descriptors by crop", "seed-descriptor-summary",
      note = "Parentheses show bed counts. A plus sign joins colours selected together on a bed. See the profiles for seasonal option availability."),
    '<p>Among the 13 amaranth entries, ', sum(repeated[, "No shattering"] == 18L),
    ' recorded No shattering on every bed, and ', sum(repeated[, "High (>50%)"] == 18L),
    ' recorded High (&gt;50%) on every bed. These are recorded shattering categories across six site-seasons.</p>',
    '<aside class="rule-note" id="cowpea-eye-choices"><p><b>Reading the cowpea eye-colour record.</b> All 24 Season 1 beds recorded Eye absent. ',
    'Cream-white was added in Season 2 and was recorded on all 48 later beds. The profiles preserve each answer and the seasonal choice lists.</p></aside>',
    '<div class="repro-topic"><h3>Cowpea seed colour combinations</h3>',
    '<p>Brown and tan is a single questionnaire option. Cream + Grey black records two selections, while Black + Cream + Grey records three. ',
    'Figure 9F covers all four cowpea entries and all 72 beds.</p>',
    descriptor_mosaic(coat, labels[["seed_color"]], "Cowpea", env, anchor = "cowpea-seed-colour", number = "9F"),
    '</div><div id="seed-descriptor-profiles">',
    '<p class="screen-note">Expand a crop for every descriptor chart and choice frequency, including unoffered seasonal choices.</p>',
    '<p class="print-note note">The HTML catalogue gives the full descriptor frequencies and exact bed and fruit profiles.</p>',
    join(profile), '</div>')
}

seed_mass_section <- function(a) {
  b <- a$mass
  b$value <- b$seed_wt_1000
  b$n <- 1L
  by_crop <- split(b, b$species_group)
  panel <- function(z, label, ticks) architecture_strip(z, label, "Mass of 1,000 seeds (g)", ticks,
    sample_label = "bed mass record", mark_below = 0L)
  overview <- do.call(rbind, lapply(by_crop, function(z) data.frame(Crop = public_crop(z$species_group[1]),
    Entries = length(unique(z$entry_id)), Beds = nrow(z), "Lowest (g)" = leaf_number(min(z$value)),
    "Median (g)" = leaf_number(median(z$value)), "Highest (g)" = leaf_number(max(z$value)),
    "Median estimated seeds per gram" = leaf_number(median(z$seeds_per_g)), check.names = FALSE)))
  profiles <- lapply(by_crop, function(w) {
    ticks <- reproductive_ticks(w$value)
    entries <- split(w, w$entry_name)
    disclosure(paste(public_crop(w$species_group[1]), "· Mass by entry"), lapply(entries, function(z) {
      entry <- z$entry_name[1]
      z <- z[order(z$season, z$location, z$block), ]
      s <- do.call(rbind, lapply(split(z, key(z$season, z$location)), function(q)
        data.frame(Season = q$season[1], Site = q$location[1], Beds = nrow(q),
          "Median mass of 1,000 seeds (g)" = leaf_number(median(q$value)),
          "Median estimated seeds per gram" = leaf_number(median(q$seeds_per_g)), check.names = FALSE)))
      rows <- data.frame(Season = z$season, Site = z$location, Block = z$block,
        "Mass of 1,000 seeds (g)" = leaf_number(z$value), "Estimated seeds per gram" = leaf_number(z$seeds_per_g),
        check.names = FALSE)
      disclosure(entry, c(
        paste0('<figure class="arch-single"><figcaption><b>', esc(entry), ' · Mass of 1,000 seeds</b><br>',
          'Each point is one bed. The dark tick marks the median of three beds in the row. S1, S2 and S3 identify seasons. Entries within this crop share the same scale.</figcaption>',
          panel(z, "One recorded mass per bed", ticks), '</figure>'),
        report_table(s, paste(esc(entry), "· Seed mass by site and season"), note = "Estimates of seeds per gram are computed for each bed before taking the median."),
        disclosure("Exact bed values", report_table(rows, paste(esc(entry), "· Seed mass by bed"),
          note = "The mass-based estimate divides 1,000 by the recorded mass in grams."))))
    }))
  })
  paste0('<h3 id="seed-mass">Post-harvest mass of 1,000 seeds</h3>',
    '<p>One mass was recorded for each of the ', fmt(nrow(b)), ' beds. The mass-based estimate of seeds per gram is 1,000 divided by that bed’s mass in grams.</p>',
    report_table(overview, "Table 11B · Mass of 1,000 seeds by crop", "seed-mass-summary",
      note = "Each bed contributes equally. The last column reports the median of the estimates calculated for individual beds."),
    '<figure id="seed-mass-figure"><figcaption><b>Figure 9E · Mass of 1,000 seeds across all eight crops</b><br>',
    'Each point represents one bed. The dark tick marks the median of the bed values in that row. S1, S2 and S3 identify seasons. ',
    'The horizontal axes use crop-specific ranges in grams. Equal values can overlap.</figcaption><div class="arch-panels">',
    join(lapply(by_crop, function(z) panel(z, public_crop(z$species_group[1]), reproductive_ticks(z$value)))),
    '</div></figure><div id="seed-mass-profiles">', join(profiles), '</div>')
}

seed_unit_profiles <- function(a) {
  b <- a$counts
  entities <- c(Crotalaria = "pod", "Ethiopian kales" = "silique", Pumpkin = "fruit")
  metrics <- c(n = "n_valid", value = "mean", median = "median", sd = "sd", low = "min", high = "max", iqr = "iqr")
  for (v in names(metrics)) b[[v]] <- b[[paste0("seeds_per_reproductive_unit_", metrics[[v]])]]
  profiles <- lapply(split(b, b$species_group), function(w) {
    crop <- w$species_group[1]
    organ <- entities[[crop]]
    w$label <- paste("Seeds per", organ)
    w$metric <- "Count"
    scales <- setNames(list(reproductive_ticks(w$value)), w$label[1])
    disclosure(paste(public_crop(crop), "· Seed-bearing organ counts"), lapply(split(w, w$entry_name), function(z) {
      entry <- z$entry_name[1]
      u <- a$units[a$units$entry_id == z$entry_id[1], ]
      u <- u[order(u$season, u$location, u$block, u$sample_position), ]
      observed <- data.frame(Season = u$season, Site = u$location, Block = u$block, Sample = u$sample_position,
        "Seeds counted" = u$seeds_per_reproductive_unit, check.names = FALSE)
      if (crop == "Pumpkin") {
        observed[["Fruit length (cm)"]] <- leaf_number(u$fruit_length_cm)
        observed[["Fruit breadth (cm)"]] <- leaf_number(u$fruit_width_cm)
        observed[["Fruit mass at maturity (g)"]] <- leaf_number(u$fruit_mass_g)
        observed[["Counted seeds per kg of whole fruit"]] <- leaf_number(u$seeds_per_kg_fruit)
      }
      disclosure(entry, c(reproductive_entry(z, scales),
        disclosure(paste("Exact counts for each sampled", organ), report_table(observed,
          paste(esc(entry), "·", paste("Seeds counted per", organ)),
          note = if (crop == "Pumpkin") "The last column divides each fruit’s seed count by its own mass in kilograms." else ""))))
    }))
  })
  paste0('<div id="seed-unit-profiles"><h3 class="screen-note">Seed counts by entry and sampled organ</h3>',
    join(profiles), '</div>')
}

pumpkin_seed_profiles <- function(a) {
  f <- a$fruit_seed
  b <- a$seed_beds
  numbers <- function(x) ifelse(is.na(x), "—", leaf_number(x))
  by_entry <- split(f, f$entry_id)
  profiles <- lapply(by_entry, function(z) {
    z$fruit <- a$fruit$sample_position[match(z$parent_fruit_id, a$fruit$sample_id)]
    z <- z[order(z$season, z$location, z$block, z$fruit), ]
    entry <- z$entry_name[1]
    w <- b[b$entry_id == z$entry_id[1], ]
    w <- w[order(w$season, w$location, w$block), ]
    summary <- data.frame(Season = w$season, Site = w$location, Block = w$block, Fruits = 3L,
      "Seed length (cm)" = numbers(w$seed_length_cm_mean), "Seed breadth (cm)" = numbers(w$seed_width_cm_mean),
      "Mean length-to-breadth ratio" = numbers(w$seed_length_width_ratio_mean),
      "Seed breadth SD among fruits (cm)" = numbers(w$seed_width_cm_sd),
      "Seed length SD among fruits (cm)" = numbers(w$seed_length_cm_sd), check.names = FALSE)
    exact <- do.call(rbind, lapply(seq_along(a$traits), function(i) {
      v <- a$traits[i]
      data.frame(Trait = paste0(names(a$traits)[i], if (i < 3L) " (cm)" else ""),
        Season = z$season, Site = z$location, Block = z$block, Fruit = z$fruit,
        "Measured seeds" = ifelse(z$season == 1L, "Reported pair", z[[paste0(v, "_n_valid")]]),
        "Reported value or mean" = numbers(z[[paste0(v, "_mean")]]),
        Median = numbers(z[[paste0(v, "_median")]]), "Sample SD" = numbers(z[[paste0(v, "_sd")]]),
        Minimum = numbers(z[[paste0(v, "_min")]]), Maximum = numbers(z[[paste0(v, "_max")]]),
        "Within-fruit IQR" = numbers(z[[paste0(v, "_iqr")]]), check.names = FALSE)
    }))
    disclosure(entry, c(report_table(summary, paste(esc(entry), "· Pumpkin seed dimensions by bed"),
      note = "Bed means weight three fruits equally. SD among fruits describes differences among the three reported values in Season 1 or the three fruit means in Seasons 2 and 3."),
      disclosure("Reported pairs, fruit means and within-fruit spread", report_table(exact,
        paste(esc(entry), "· Pumpkin seed dimensions by sampled fruit"),
        note = "The fruit number identifies the same sampled fruit in the exact seed-count table for that entry, season, site and block. A dash marks statistics unavailable for the Season 1 reported pair."))))
  })
  paste0('<div id="pumpkin-seed-profiles" class="screen-note"><h3>Pumpkin seed dimension profiles</h3>',
    '<p>Expand an entry for all 18 bed summaries and all 54 fruit records.</p>', join(profiles), '</div>')
}

seed_section <- function(d, p, design) {
  a <- seed_data(d, design)
  paste0('<section id="fruit-to-seed"><span class="tag">09 · Fruit-to-seed structure and seed identity</span>',
    '<h2>What was recorded about seeds and their parent organs?</h2>',
    '<p class="lede">Seed and post-harvest profiles cover all 39 entries and 702 beds. Seed counts within sampled organs cover Crotalaria, Ethiopian kales and pumpkin. ',
    'Pumpkin links seed dimensions to the sampled fruit. The post-harvest mass and colour records describe the bed.</p>',
    '<p class="screen-note">Choose a profile for <a href="#seed-unit-profiles">seed counts by organ</a>, <a href="#pumpkin-seed-profiles">pumpkin dimensions</a>, ',
    '<a href="#seed-mass-profiles">mass by crop and entry</a> or <a href="#seed-descriptor-profiles">descriptor frequencies</a>.</p>',
    seed_counts_and_fruit(a), pumpkin_seed_dimensions(a), seed_unit_profiles(a), pumpkin_seed_profiles(a),
    seed_mass_section(a), seed_descriptor_section(d, p, design), '</section>')
}

consistency_records <- function(d, design) {
  ids <- c("species_group", "entry_name", "season", "location")
  record <- function(z, value, trait, basis, chapter, mode = "field") {
    keep <- !is.na(value)
    data.frame(z[keep, ids], unit = if (mode == "field") z$bed_id[keep] else z$batch_id[keep],
      trait = rep_len(trait, nrow(z))[keep], basis = rep_len(basis, nrow(z))[keep],
      chapter = chapter, mode = mode, value = value[keep], row.names = NULL)
  }
  metrics <- function(z, fields, basis, chapter, mode = "field") {
    do.call(rbind, lapply(seq_along(fields), function(i)
      record(z, z[[fields[i]]], names(fields)[i], basis, chapter, mode)))
  }
  b <- design$beds
  g <- design$batches
  g$final_percent <- 100 * g$final_recorded_fraction
  leaf <- d$leaf_summary
  stalk <- d$stalk_summary
  timing <- timing_data(d, design)
  architecture <- architecture_data(d, design)$records
  fruit <- reproductive_data(d, design)
  seeds <- d$seed_bearing_unit_summary
  dimensions <- d$seed_summary
  seed_fruits <- d$seed_fruit_summary
  seed_spreads <- c("Within-fruit pumpkin seed length IQR (cm)" = "seed_length_cm_iqr",
    "Within-fruit pumpkin seed breadth IQR (cm)" = "seed_width_cm_iqr",
    "Within-fruit pumpkin seed length-to-breadth ratio IQR" = "seed_length_width_ratio_iqr")
  for (field in seed_spreads) {
    measured <- !is.na(seed_fruits[[field]])
    groups <- split(seed_fruits[[field]][measured], seed_fruits$bed_id[measured])
    assert(all(lengths(groups) == 3L) && setequal(names(groups), dimensions$bed_id[dimensions$season > 1L]),
      "Within-fruit seed spread requires three measured fruits in each later-season bed.")
    dimensions[[field]] <- unname(vapply(groups, mean, 0)[dimensions$bed_id])
  }
  pumpkin <- b$species_group == "Pumpkin"
  timing_records <- lapply(seq_along(timing$events), function(i) {
    q <- timing$events[i]
    labels <- ifelse(pumpkin, timing_labels(timing, "Pumpkin")[i], timing$labels[i])
    record(b, b[[paste0(q, "_das")]], paste0(labels, " (days after sowing)"), "Recorded bed date relative to sowing", 6L)
  })
  interval_labels <- c("First flower to 50% flowering", "50% flowering to 50% fruiting",
    "50% fruiting to colour-change maturity", "First flower to colour-change maturity",
    "First flower to first harvest", "Colour-change maturity to first harvest", "First to last recorded harvest")
  interval_records <- lapply(seq_along(timing$intervals), function(i) {
    label <- interval_labels[i]
    if (i %in% c(1L, 4L, 5L)) label <- ifelse(pumpkin, sub("First flower", "First female flower", label), label)
    if (i %in% c(5L, 6L)) label <- ifelse(pumpkin,
      sub("harvest", "commercial-stage harvest", label), label)
    record(b, b[[names(timing$intervals)[i]]], paste0(label, " (days)"), "Paired dates from the same bed", 6L)
  })
  count_label <- c(Crotalaria = "Seeds counted per pod", `Ethiopian kales` = "Seeds counted per silique",
    Pumpkin = "Seeds counted per fruit")
  out <- do.call(rbind, c(list(
    metrics(g, c("Germination by last recorded count (%)" = "final_percent",
      "First germination (days after sowing)" = "first_positive_curve_day",
      "Last recorded germination (days after sowing)" = "last_positive_curve_day",
      "Mean germination time (days after sowing)" = "mean_recorded_germination_day",
      "First-to-last recorded germination span (days)" = "observed_germination_span_days"),
      "One nursery batch per setting", 3L, "batch"),
    metrics(leaf, c("Sampled leaf or leaflet length (cm)" = "leaf_length_cm_mean",
      "Sampled leaf or leaflet breadth (cm)" = "leaf_width_cm_mean",
      "Paired leaf or leaflet length-to-breadth ratio" = "leaf_length_width_ratio_mean"),
      "Mean of ten paired measurements per bed", 5L),
    metrics(leaf, c("Within-bed leaf or leaflet length IQR (cm)" = "leaf_length_cm_iqr",
      "Within-bed leaf or leaflet breadth IQR (cm)" = "leaf_width_cm_iqr",
      "Within-bed leaf or leaflet length-to-breadth ratio IQR" = "leaf_length_width_ratio_iqr"),
      "Middle-50% spread of ten measurements per bed", 5L),
    record(stalk, stalk$stalk_length_cm_mean, "Inflorescence stalk length (cm)",
      ifelse(stalk$season == 1L, "Season 1 direct bed record", "Mean of ten stalks per bed in Seasons 2 and 3"), 6L),
    record(stalk, stalk$stalk_length_cm_iqr, "Within-bed inflorescence stalk length IQR (cm)",
      "Middle-50% spread of ten stalks per bed in Seasons 2 and 3", 6L),
    record(architecture, architecture$value, architecture$label,
      ifelse(architecture$direct, "Season 1 direct bed record",
        ifelse(architecture$species_group == "Pumpkin", "Mean of three plants per bed in Seasons 2 and 3", "Mean of sampled plants per bed")), 7L),
    record(architecture, architecture$iqr, paste("Within-bed IQR ·", architecture$label),
      ifelse(architecture$species_group == "Pumpkin", "Middle-50% spread of three plants per bed in Seasons 2 and 3",
        "Middle-50% spread of sampled plants per bed"), 7L),
    record(fruit, fruit$value, fruit$label, "Mean of measured organs or plants per bed", 8L),
    record(fruit, fruit$iqr, paste("Within-bed IQR ·", fruit$label), "Middle-50% spread of measured organs or plants per bed", 8L),
    record(seeds, seeds$seeds_per_reproductive_unit_mean, count_label[seeds$species_group],
      "Mean of counted organs per bed", 9L),
    record(seeds, seeds$seeds_per_reproductive_unit_iqr,
      paste("Within-bed IQR ·", count_label[seeds$species_group]), "Middle-50% spread of counted organs per bed", 9L),
    record(seeds, seeds$seeds_per_kg_fruit_mean, "Seeds counted per kilogram of sampled fruit",
      "Mean of paired seed-count-to-mass ratios per bed", 9L),
    metrics(dimensions, c("Pumpkin seed length (cm)" = "seed_length_cm_mean",
      "Pumpkin seed breadth (cm)" = "seed_width_cm_mean",
      "Pumpkin seed length-to-breadth ratio" = "seed_length_width_ratio_mean"),
      ifelse(dimensions$season == 1L, "Mean of three direct fruit-level values per bed in Season 1",
        "Mean of three fruit means per bed, ten seeds per fruit, in Seasons 2 and 3"), 9L),
    metrics(dimensions, seed_spreads, "Mean of three within-fruit IQRs per bed, ten seeds per fruit, in Seasons 2 and 3", 9L),
    metrics(b, c("Mass of 1,000 seeds (g)" = "seed_wt_1000", "Estimated seeds per gram" = "seeds_per_g"),
      "One mass record per bed", 9L)), timing_records, interval_records))
  assert(all(is.finite(out$value)) && !anyDuplicated(with(out, key(unit, trait, basis))),
    "Consistency records must have one finite value per trait, basis and unit.")
  out
}

consistency_estimates <- function(records, env) {
  groups <- split(records, with(records, key(chapter, species_group, trait, basis, entry_name)))
  do.call(rbind, lapply(groups, function(z) {
    setting <- match(key(z$location, z$season), key(env$location, env$season))
    values <- split(z$value, factor(setting, levels = seq_len(nrow(env))))
    n <- lengths(values)
    assert(!anyNA(setting) && all(n <= if (z$mode[1] == "field") 3L else 1L),
      "Consistency estimates exceed the setting's experimental units.")
    stats <- t(vapply(values, function(v) {
      if (!length(v)) return(rep(NA_real_, 3))
      c(stats::median(v), min(v), max(v))
    }, numeric(3)))
    data.frame(z[1, c("species_group", "entry_name", "trait", "basis", "chapter", "mode")],
      medians = I(list(stats[, 1])), lows = I(list(stats[, 2])), highs = I(list(stats[, 3])),
      support = I(list(n)), row.names = NULL)
  }))
}

consistency_descriptors <- function(d, p, design) {
  sections <- c("vegetative", "inflorescence", "fruit", "seed", "post_harvest")
  data <- lapply(sections, function(s) {
    x <- field_descriptor_data(d, p, design, s)
    x$answers$section <- s
    x
  })
  a <- do.call(rbind, lapply(data, `[[`, "answers"))
  options <- do.call(c, lapply(data, `[[`, "options"))
  labels <- sub("color", "colour", do.call(c, lapply(data, `[[`, "labels")), ignore.case = TRUE)
  names(labels) <- unlist(lapply(data, function(x) names(x$labels)), use.names = FALSE)
  labels["eye_color"] <- "Cowpea seed eye colour"
  labels["seed_size"] <- "Scored seed size (mm categories)"
  groups <- split(a, key(a$species_group, a$question))
  profiles <- lapply(groups, function(z) {
    crop <- z$species_group[1]
    question <- z$question[1]
    seasons <- sort(unique(z$season))
    offered <- options[key(crop, question, seasons)]
    choice_sets <- vapply(offered, function(x) paste(sort(x, method = "radix"), collapse = "\034"), "")
    assert(all(lengths(offered) > 0L) && all(nzchar(choice_sets)), "Descriptor offered choices are missing.")
    domains <- split(seasons, match(choice_sets, unique(choice_sets)))
    lapply(domains, function(s) {
      w <- z[z$season %in% s, ]
      settings <- key(w$season, w$location)
      grid <- table(w$entry_name, settings)
      assert(ncol(grid) == 2L * length(s) && all(grid == 3L), "Descriptor setting support differs from design.")
      entries <- rownames(grid)
      states <- sort(unique(w$state), method = "radix")
      same <- between <- within <- 0
      # Across settings, each ordered entry pair and each pair of beds carry equal weight.
      counts <- lapply(colnames(grid), function(e)
        table(factor(w$entry_name[settings == e], entries), factor(w$state[settings == e], states)))
      for (i in seq_along(counts)) {
        x <- counts[[i]]
        within <- within + sum(x * (x - 1)) / (6 * length(entries))
        for (j in seq_len(i - 1L)) {
          y <- counts[[j]]
          match_counts <- tcrossprod(unclass(x), unclass(y))
          same <- same + sum(diag(match_counts)) / (9 * length(entries))
          if (length(entries) > 1L)
            between <- between + sum(match_counts[row(match_counts) != col(match_counts)]) /
              (9 * length(entries) * (length(entries) - 1L))
        }
      }
      invariant <- vapply(entries, function(e) length(unique(w$state[w$entry_name == e])) == 1L, TRUE)
      exclusive <- if (length(entries) == 1L) setNames(NA, entries) else vapply(entries, function(e) {
        x <- unique(w$state[w$entry_name == e])
        length(x) == 1L && all(w$entry_name[w$state == x] == e)
      }, TRUE)
      pairs <- choose(length(counts), 2L)
      prevalence <- do.call(rbind, lapply(states, function(state) {
        hit <- w$state == state
        data.frame(Response = state, Beds = sum(hit), Share = pct(mean(hit)),
          Entries = length(unique(w$entry_name[hit])), Settings = length(unique(settings[hit])))
      }))
      mode <- if (length(states) == 1L) "One response across the crop" else if (all(invariant))
        "Responses differ only between entries" else if (within == length(counts))
        "Responses change between settings" else "Beds differ within at least one setting"
      unique_entries <- entries[which(exclusive)]
      matches <- data.frame(Entry = unique_entries,
        Response = w$state[match(unique_entries, w$entry_name)], stringsAsFactors = FALSE)
      w$descriptor <- labels[[question]]
      w$choice_period <- paste(s, collapse = ", ")
      list(crop = crop, label = labels[[question]], seasons = s, n = nrow(w), entries = length(entries),
        same = same / pairs, between = if (length(entries) > 1L) between / pairs else NA_real_,
        within = within / length(counts), mode = mode, invariant = sum(invariant), exclusive = sum(exclusive),
        prevalence = prevalence, matches = matches, answers = w)
    })
  })
  unlist(profiles, recursive = FALSE)
}

consistency_norm <- function(z, crop, env) {
  colours <- c("#136a8b", "#a94718", "#775398", "#19765c", "#a02754", "#665900",
    "#344a92", "#047a83", "#783b23", "#534959", "#2b702f", "#975b07", "#7a344d")
  dashes <- rep(c("none", "5 2", "2 2", "6 2 2 2"), length.out = nrow(z))
  assert(nrow(z) <= length(colours), "A flowering panel needs more entry styles.")
  legend <- paste0('<li><svg viewBox="0 0 26 10" aria-hidden="true"><line x1="1" x2="25" y1="6" y2="6" stroke="',
    colours[seq_len(nrow(z))], '" stroke-width="2.3" stroke-dasharray="', dashes, '"/></svg>',
    '<span>', esc(z$entry_name), '</span></li>')
  ticks <- pretty(range(unlist(c(z$lows, z$highs))), n = 4)
  sy <- function(value) 144 - 104 * (value - min(ticks)) / diff(range(ticks))
  site_names <- unique(env$location)
  axes <- paste0('<text class="arch-axis" x="54" y="', sy(ticks) + 4,
    '" text-anchor="end">', ticks, '</text>')
  panels <- lapply(seq_along(site_names), function(i) {
    where <- which(env$location == site_names[i])
    x <- c(81, 127, 173) + 185 * (i - 1L)
    lines <- paste0('<line class="arch-grid" x1="', x[1] - 16, '" x2="', x[3] + 16, '" y1="', sy(ticks),
      '" y2="', sy(ticks), '"/>')
    paths <- lapply(seq_len(nrow(z)), function(j) {
      mids <- z$medians[[j]][where]
      low <- z$lows[[j]][where]
      high <- z$highs[[j]][where]
      title <- paste0(z$entry_name[j], " · ", site_names[i], " · median days by season: ", paste(mids, collapse = ", "))
      bars <- paste0('<line class="consistency-bed-range" x1="', x, '" x2="', x,
        '" y1="', sy(low), '" y2="', sy(high), '"/>')
      points <- paste0('<circle class="consistency-dot" cx="', x, '" cy="', sy(mids), '" r="2.6"/>')
      paste0('<g class="consistency-entry" style="color:', colours[j], '"><title>', esc(title), '</title>', join(bars),
        '<polyline class="consistency-trajectory" stroke-dasharray="', dashes[j], '" points="',
        paste(x, sy(mids), sep = ",", collapse = " "),
        '"/>', join(points), '</g>')
    })
    paste0('<text class="arch-axis arch-site" text-anchor="middle" x="', x[2], '" y="24">', site_names[i],
      '</text>', join(lines), join(paths), join(paste0('<text class="arch-axis" text-anchor="middle" x="',
      x, '" y="162">', env$season[where], '</text>')))
  })
  event <- if (crop == "Pumpkin") "First female flower" else "First flower emergence"
  paste0('<div class="arch-panel"><h4>', esc(public_crop(crop)), ' · ', nrow(z),
    if (nrow(z) == 1L) ' entry' else ' entries', '</h4><svg viewBox="0 0 400 186" role="img" aria-label="',
    esc(paste(event, "by site and season for", public_crop(crop))),
    '"><text class="arch-axis" transform="translate(18 94) rotate(-90)" text-anchor="middle">Days after sowing</text>',
    join(axes), join(panels), '<text class="arch-axis" x="220" y="181" text-anchor="middle">Season</text></svg>',
    '<ul class="consistency-key" aria-label="Entry colours and line styles">', join(legend), '</ul></div>')
}

flowering_ranges <- function(z) {
  response <- vapply(z$medians, function(x) diff(range(x)), 0)
  omitted <- lapply(z$medians, function(x) vapply(seq_along(x), function(i) diff(range(x[-i])), 0))
  data.frame(Entry = z$entry_name, Crop = z$species_group, Range = response, Reduced = vapply(omitted, min, 0),
    Omitted = I(lapply(omitted, function(x) which(x == min(x)))))
}

flowering_range_panel <- function(z, crop, ticks) {
  sx <- function(x) 12 + 150 * x / max(ticks)
  rules <- paste0('<line class="arch-grid" x1="', sx(ticks), '" x2="', sx(ticks), '" y1="0" y2="20"/>')
  axis <- paste0('<text x="', sx(ticks), '" y="16" text-anchor="middle" font-size="12" fill="#162d26">', ticks, '</text>')
  marks <- vapply(seq_len(nrow(z)), function(i) {
    left <- sx(z$Reduced[i])
    right <- sx(z$Range[i])
    label <- paste(z$Range[i], "days across six settings, smallest range", z$Reduced[i], "days across five")
    paste0('<div class="flowering-range-row"><span>', esc(z$Entry[i]), '</span>',
      '<svg viewBox="0 0 175 20" role="img" aria-label="', esc(label), '"><title>', esc(label), '</title>',
      join(rules), '<line x1="', left, '" x2="', right, '" y1="10" y2="10" stroke="#237060" stroke-width="1.8"/>',
      '<circle cx="', right, '" cy="10" r="4" fill="#237060"/>',
      '<circle cx="', left, '" cy="10" r="', if (left == right) 1.8 else 3.6,
      '" fill="white" stroke="#237060" stroke-width="1.25"/></svg></div>')
  }, "")
  paste0('<div class="arch-panel"><h4>', esc(public_crop(crop)), '</h4>',
    '<div class="flowering-range-row flowering-range-axis"><span>Entry · Range in days</span>',
    '<svg viewBox="0 0 175 20" aria-hidden="true">', join(axis), '</svg></div>', join(marks), '</div>')
}

consistency_table <- function(z, env, crop, entry) {
  f <- function(value) formatC(value, digits = 2, format = "f", drop0trailing = TRUE)
  observed <- vapply(z$support, function(n) sum(n > 0L), 0L)
  centre <- vapply(z$medians, function(x) mean(x, na.rm = TRUE), 0)
  spread <- vapply(z$medians, function(x) diff(range(x, na.rm = TRUE)), 0)
  source <- c(`3` = "nursery-atlas", `5` = "leaf-profiles", `6` = "timing-profiles",
    `7` = "architecture-profiles", `8` = "reproductive-profiles", `9` = "fruit-to-seed")
  groups <- split(seq_len(nrow(z)), z$chapter)
  titles <- c(`3` = "Nursery germination", `5` = "Leaf geometry", `6` = "Developmental timing and stalk length",
    `7` = "Plant architecture", `8` = "Reproductive measurements", `9` = "Seed and post-harvest measurements")
  join(lapply(names(groups), function(chapter) {
    i <- groups[[chapter]]
    data <- data.frame(Trait = z$trait[i], `Unit and measurement basis` = z$basis[i], check.names = FALSE)
    cells <- cbind(esc(data$Trait), esc(data[[2]]))
    for (j in seq_len(nrow(env))) {
      data[[paste(env$location[j], paste0("Season ", env$season[j]), sep = " · ")]] <- ""
      cells <- cbind(cells, vapply(i, function(k) {
        n <- z$support[[k]][j]
        if (n == 0L) return('<span class="consistency-empty">—</span>')
        mid <- f(z$medians[[k]][j])
        if (z$mode[k] == "batch") return(paste0('<span class="consistency-value">', mid, '<small>1 batch</small></span>'))
        paste0('<span class="consistency-value">', mid, '<small>', f(z$lows[[k]][j]), ' to ',
          f(z$highs[[k]][j]), '<br>', n, if (n == 1L) ' bed' else ' beds', '</small></span>')
      }, ""))
    }
    data[["Settings with values"]] <- observed[i]
    data[["Mean of available setting values"]] <- f(centre[i])
    data[["Range of available setting values"]] <- ifelse(observed[i] > 1L, f(spread[i]), "—")
    cells <- cbind(cells, as.matrix(data[(ncol(data) - 2L):ncol(data)]))
    report_table(data, paste0(esc(entry), " (", esc(public_crop(crop)), ") · ",
      '<a href="#', source[[chapter]], '">', titles[[chapter]], '</a>'), cells = cells,
      note = paste("Field cells show the median, lowest to highest and number of beds.",
        "Nursery cells show one batch value. A dash marks an unavailable estimate, for example when the form did not request the trait or when too few subsamples supported a spread."))
  }))
}

consistency_descriptor_tables <- function(profiles, crops) {
  modes <- c("One response across the crop", "Responses differ only between entries",
    "Responses change between settings", "Beds differ within at least one setting")
  overview <- do.call(rbind, lapply(crops, function(crop) {
    z <- Filter(function(x) x$crop == crop, profiles)
    full <- vapply(z, function(x) length(x$seasons) == 3L, TRUE)
    categories <- vapply(z[full], `[[`, "", "mode")
    counts <- as.list(as.integer(table(factor(categories, levels = modes))))
    names(counts) <- modes
    data.frame(Crop = public_crop(crop), `Comparable across all seasons` = sum(full),
      as.data.frame(counts, check.names = FALSE), `Questions with different seasonal choices` =
        length(unique(vapply(z[!full], `[[`, "", "label"))), check.names = FALSE)
  }))
  groups <- lapply(crops, function(crop) {
    z <- Filter(function(x) x$crop == crop, profiles)
    names <- vapply(z, function(x) paste(x$label, "· Seasons", paste(x$seasons, collapse = ", ")), "")
    index <- do.call(rbind, lapply(seq_along(z), function(i) {
      x <- z[[i]]
      data.frame(Descriptor = names[i], `Pattern of responses` = x$mode, `Beds with a response` = x$n,
        `Same entry across settings` = pct(x$same),
        `Different entries across settings` = if (is.na(x$between)) "One entry evaluated" else pct(x$between),
        `Within a setting and entry` = pct(x$within),
        `Entries with one response` = paste(x$invariant, "of", x$entries),
        `Entries with a response unique to them in every bed` = if (is.na(x$exclusive)) "One entry evaluated" else
          paste(x$exclusive, "of", x$entries), check.names = FALSE)
    }))
    prevalence <- lapply(seq_along(z), function(i) report_table(z[[i]]$prevalence,
      paste0(esc(public_crop(crop)), " · ", esc(names[i]), " · Recorded response frequencies"),
      note = paste(z[[i]]$n, "beds with a response. Entries and settings count where each response was observed.")))
    disclosure(paste(public_crop(crop), "· Agreement and state prevalence"),
      c(report_table(index, paste0(esc(public_crop(crop)), " · Exact response agreement"),
        note = paste("Percentages are the share of bed pairs with identical recorded responses.",
          "A response unique to an entry was recorded in every bed of that entry and in zero beds of the other entries in the crop.")),
        disclosure("Response frequencies, including rare responses", prevalence)))
  })
  list(overview = overview, groups = groups)
}

consistency_section <- function(design, estimates, descriptors, env) {
  entries <- design$entries
  crops <- unique(entries$species_group)
  flowering <- estimates[grepl("^First (female )?flower emergence", estimates$trait), ]
  assert(setequal(flowering$entry_name, entries$entry_name) && nrow(flowering) == nrow(entries) &&
    all(vapply(flowering$support, function(n) length(n) == 6L && all(n == 3L), TRUE)),
    "Every entry must have three beds in each first-flowering setting.")
  by_crop <- split(flowering, flowering$species_group)
  norms <- lapply(crops, function(crop) consistency_norm(by_crop[[crop]], crop, env))
  ranges <- flowering_ranges(flowering)
  ticks <- pretty(c(0, max(ranges$Range)), n = 5)
  range_panels <- lapply(crops, function(crop) flowering_range_panel(ranges[ranges$Crop == crop, ], crop, ticks))
  index <- consistency_descriptor_tables(descriptors, crops)
  site_differences <- function(z) {
    assert(all(vapply(z$medians, function(x) length(x) == 6L && all(is.finite(x)), TRUE)),
      "The site comparison requires all six setting values.")
    x <- do.call(rbind, z$medians)
    x[, c(1, 3, 5), drop = FALSE] - x[, c(2, 4, 6), drop = FALSE]
  }
  reversal <- function(z) sum(apply(site_differences(z), 1L, function(a) any(a < 0) && any(a > 0)))
  compare <- do.call(rbind, lapply(crops, function(crop) {
    z <- estimates[estimates$species_group == crop, ]
    value <- function(label) reversal(z[z$trait == label, ])
    data.frame(Crop = public_crop(crop), Entries = nrow(by_crop[[crop]]),
      `Germination by last count` = value("Germination by last recorded count (%)"),
      `First flowering` = reversal(by_crop[[crop]]),
      `Leaf or leaflet length` = value("Sampled leaf or leaflet length (cm)"),
      `Mass of 1,000 seeds` = value("Mass of 1,000 seeds (g)"), check.names = FALSE)
  }))
  shifts <- lapply(crops, function(crop) {
    z <- estimates[estimates$species_group == crop, ]
    germination <- z[z$trait == "Germination by last recorded count (%)", ]
    leaves <- z[z$trait == "Sampled leaf or leaflet length (cm)", ]
    seed <- z[z$trait == "Mass of 1,000 seeds (g)", ]
    trait <- c("Germination by last count (percentage points)",
      if (crop == "Pumpkin") "First female flower (days)" else "First flowering (days)",
      "Leaf or leaflet length (cm)", "Mass of 1,000 seeds (g)")
    tables <- Map(function(x, label) {
      values <- site_differences(x)
      formatted <- ifelse(values == 0, "0", formatC(values, digits = 2, format = "f",
        drop0trailing = TRUE, flag = "+"))
      t <- data.frame(Entry = x$entry_name, `Season 1` = formatted[, 1], `Season 2` = formatted[, 2],
        `Season 3` = formatted[, 3], check.names = FALSE)
      cells <- matrix(esc(as.matrix(t)), nrow(t))
      for (i in 1:3) cells[, i + 1] <- paste0('<span style="display:block;background:',
        ifelse(values[, i] > 0, "#e3f1ec", ifelse(values[, i] < 0, "#faeddc", "#fff")),
        ';padding:2px 4px">', cells[, i + 1], '</span>')
      report_table(t, paste(esc(public_crop(crop)), "·", esc(label)), cells = cells,
        note = "Emmaloba minus Essunza. Positive means higher at Emmaloba. Negative means higher at Essunza.")
    }, list(germination, by_crop[[crop]], leaves, seed), trait)
    disclosure(public_crop(crop), paste0('<div class="consistency-shifts">', join(tables), '</div>'))
  })
  full <- Filter(function(x) length(x$seasons) == 3L, descriptors)
  fixed <- sum(vapply(full, function(x) x$mode == "One response across the crop", TRUE))
  diagnostic <- Filter(function(x) x$mode == "Responses differ only between entries", full)
  distinguishing <- do.call(rbind, lapply(Filter(function(x) nrow(x$matches) > 0L, full), function(x)
    data.frame(Crop = public_crop(x$crop), Descriptor = x$label, x$matches,
      `Beds of this entry` = "18 of 18", `Beds of the other entries in the crop` = paste("0 of", x$n - 18L),
      check.names = FALSE)))
  evidence <- cbind(
    paste0(esc(distinguishing$Entry), "<small>", esc(distinguishing$Crop), "</small>"),
    paste0(esc(distinguishing$Response), "<small>", esc(distinguishing$Descriptor), "</small>"),
    paste0("<b>", distinguishing[[5]], "</b> for this entry<br><b>", distinguishing[[6]], "</b> for other entries"))
  group_profiles <- lapply(crops, function(crop) {
    z <- estimates[estimates$species_group == crop, ]
    roster <- entries$entry_name[entries$species_group == crop]
    timing <- ranges[match(roster, ranges$Entry), ]
    compare_table <- data.frame(Entry = roster,
      `Six-setting range (days)` = timing$Range,
      `Smallest five-setting range (days)` = timing$Reduced,
      `Setting that can be omitted to give the smallest range` = vapply(timing$Omitted, function(i)
        paste(paste0(env$location[i], " (Season ", env$season[i], ")"), collapse = ", "), ""), check.names = FALSE)
    disclosure(paste(public_crop(crop), "·", length(roster), if (length(roster) == 1L) "entry" else "entries"),
      c(report_table(compare_table, paste0(esc(public_crop(crop)), " · Range of first flowering"),
        note = "Range is latest minus earliest site-season median, in days after sowing."),
        lapply(roster, function(entry) disclosure(entry, consistency_table(z[z$entry_name == entry, ], env, crop, entry),
          paste0("setting-profile-", entries$entry_id[match(entry, entries$entry_name)])))))
  })
  figure <- function(id, number, heading, caption, panels) {
    rows <- split(panels, ceiling(seq_along(panels) / 2))
    paste0('<figure id="', id, '"><figcaption><b>Figure ', number, ' · ', heading, '</b><br>',
      caption, '</figcaption>', join(vapply(rows, function(x)
        paste0('<div class="arch-panels consistency-grid-row">', join(x), '</div>'), "")), '</figure>')
  }
  paste0('<section id="observed-consistency"><span class="tag">10 · Consistency across observed environments</span>',
    '<h2>Which entry characteristics persisted across sites and seasons?</h2>',
    '<p>The six settings are the combinations of Emmaloba and Essunza with three growing seasons. Each entry has three separately randomized field beds per setting and one nursery batch per setting. Field comparisons give each bed equal weight after summarizing its subsamples. Nursery comparisons use one batch value per setting.</p>',
    '<h3>How often did the ordering of the two sites reverse?</h3>',
    report_table(compare, "Table 10A · Entries whose site ordering reversed between seasons", "consistency-reversals",
      note = paste("A reversal means Emmaloba was higher in at least one season and Essunza was higher in another.",
        "Ties do not establish a reversal. Field values are medians of three beds. Nursery values are percentages of seeds sown by the last recorded count.",
        "Pumpkin first flowering refers to the first female flower.")),
    '<p>First flowering was earlier at Emmaloba in every season for all three spider plant entries. In amaranth, all 13 entries changed which site flowered first between Seasons 1 and 2. The entries counted in each column can differ, so a reversal in one trait does not establish a reversal in another. See the <a href="#consistency-profiles">six-setting entry tables</a> for the direction and size of each difference.</p>',
    disclosure("See the size and direction of site differences by entry and season", shifts),
    figure("consistency-flowering", "10A", "First flowering across the six field settings",
      paste("Each dot marks the median flowering day of three beds for one entry in one setting.",
        "Vertical bars span the earliest to latest bed within that setting. Each line joins the same entry’s seasonal medians within a site, using separate beds each season.",
        "Each crop legend identifies entries by colour and line style. Pumpkin records first female flowering.",
        "Both sites use the same day scale within each crop."), norms),
    figure("consistency-responsiveness", "10B", "How much did one setting affect the observed flowering range?",
      paste("For each entry, the filled dot shows the difference between its latest and earliest median flowering day across all six settings.",
        "The open dot shows the smallest range after omitting one setting at a time. The connector shows how much the range can shrink.",
        "A ring inside a filled dot marks equal ranges. All crops share one scale. Pumpkin records first female flowering.",
        'The <a href="#consistency-profiles">entry tables</a> identify the omitted settings.'), range_panels),
    '<p>The Ethiopian kale flowering range was 48 days across six settings and 8 days across the five most similar settings. The corresponding ranges for <i>Cucurbita pepo</i> GBK 054190M1 were 81 and 48 days. The kale range depended more strongly on one setting.</p>',
    '<div id="consistency-descriptors"><h3>Which descriptors separated entries?</h3><p>Across the eight crops, ', fixed,
    ' of ', length(full), ' crop–descriptor comparisons with unchanged choices had a single recorded response. Two questions gave responses that differed between entries while remaining uniform within each entry across all settings. These were ',
    esc(tolower(diagnostic[[1]]$label)), ' in ', esc(tolower(diagnostic[[1]]$crop)), ' and ',
    esc(tolower(diagnostic[[2]]$label)), ' in ', esc(tolower(diagnostic[[2]]$crop)), '.</p>',
    report_table(index$overview, "Table 10B · How recorded descriptors vary within each crop",
      note = paste("Each comparable question contributes to one response pattern.",
        "The between-setting category requires agreement among the three beds of every entry within each setting.",
        "Questions with changed choices have separate results by questionnaire period.")),
    report_table(distinguishing, "Table 10C · Recorded responses that distinguished individual entries",
      id = "consistency-distinguishing", cells = evidence,
      headings = c("Entry and crop", "Response and descriptor", "Beds recording this response"),
      note = paste("Each listed response was recorded in every bed of the named entry and in zero beds of the other entries of that crop.",
        "Only descriptors with the same choices in all three seasons are included.")),
    '<p>These five responses can help distinguish four entries within this collection. Shared responses can still separate groups of entries. Ethiopian kales had one entry, so there was no second entry to compare within that crop.</p>',
    '<p>Agreement is the percentage of paired beds with identical responses, including the complete combination for questions allowing multiple selections. Within a setting, compare distinct beds of the same entry. Across settings, compare every pair of settings and all bed pairs, separately for the same and different entries. Entries and setting pairs carry equal weight. Response frequencies include the numbers of entries and settings where each response occurred. Identification applies to the evaluated collection and requires further validation for use in other settings.</p>',
    '<p><a href="#seed-descriptor-profiles">Seed and post-harvest descriptor profiles</a> and the <a href="#evidence">seasonal questionnaire comparison</a> document the available choices.</p>',
    join(index$groups), '</div>',
    '<h3 id="consistency-profiles">Six-setting estimates by crop and entry</h3>',
    '<p>The mean and range give equal weight to each available site-season value. The range is the maximum minus the minimum. Field values are bed medians, with the observed bed span and sample size in each cell. Within-bed interquartile range (IQR) measures the spread of the middle 50% of subsamples before summarizing across beds. Batch values come from the recorded nursery window. Threshold crossings are shown as observation intervals in the <a href="#nursery-atlas">batch records</a>.</p>',
    '<p>Read estimates alongside their measurement basis and support. The <a href="#stalk-length">Season 1 direct stalk values</a>, <a href="#architecture-pumpkin">Season 1 pumpkin vine and lateral records</a> and <a href="#pumpkin-seed-profiles">Season 1 direct pumpkin seed dimensions</a> appear separately from later repeated measurements. The pumpkin 50% flowering question and the dedicated Spider plant Pod measurements begin in Season 2. Spider plant’s <a href="#reproductive-measurements">Fruit/Silique and dedicated Pod records</a> remain separate. The <a href="#wakamba-maturity">Wakamba maturity note</a> documents the Day 455 record that contributes to the bed span.</p>',
    join(group_profiles), '</section>')
}

entry_day <- function(x) formatC(x, digits = 2, format = "f", drop0trailing = TRUE)

entry_measurements <- function(z, title) {
  stats <- vapply(z$medians, function(x) {
    x <- x[!is.na(x)]
    c(stats::median(x), min(x), max(x), length(x))
  }, numeric(4))
  y <- data.frame(Trait = z$trait, `Median and observed range` = "",
    Settings = paste(stats[4, ], "of 6"), check.names = FALSE)
  cells <- cbind(paste0(esc(y$Trait), "<small>", esc(z$basis), "</small>"),
    paste0("<b>", entry_day(stats[1, ]), "</b><small>", entry_day(stats[2, ]), " to ",
      entry_day(stats[3, ]), "</small>"), esc(y$Settings))
  paste0('<div class="entry-measurements">', report_table(y, esc(title), cells = cells), '</div>')
}

entry_identity <- function(a, title) {
  groups <- split(a, factor(key(a$question, a$choice_period), levels = unique(key(a$question, a$choice_period))))
  y <- do.call(rbind, lapply(groups, function(x) {
    counts <- sort(table(x$state), decreasing = TRUE)
    swatch <- if (x$question[1] %in% colour_descriptors) vapply(descriptor_hues(names(counts)), function(p) {
      stops <- seq(0, 100, length.out = length(p) + 1L)
      fill <- if (length(p) == 1L) p else paste0("linear-gradient(90deg,",
        paste(p, paste0(stops[-length(stops)], "%"), paste0(stops[-1L], "%"), collapse = ","), ")")
      paste0('<i aria-hidden="true" style="background:', fill, '"></i>')
    }, "") else ""
    data.frame(Descriptor = x$descriptor[1], Season = x$choice_period[1],
      Responses = paste0('<div class="entry-counts">', join(paste0("<span>", swatch, esc(names(counts)),
        " <b>", as.integer(counts), " of ", nrow(x), "</b></span>")), '</div>'))
  }))
  cells <- cbind(esc(y$Descriptor), esc(y$Season), y$Responses)
  paste0('<div class="entry-identity">', report_table(y, esc(title), cells = cells,
    headings = c("Descriptor", "Seasons", "Response and number of beds")), '</div>')
}

entry_calendar <- function(events, env, title) {
  short <- c("First flower", "50% flowering", "50% fruiting", "Maturity", "First harvest", "Last harvest")
  cols <- match(events$trait, paste0(c("First flower emergence", "50% flowering",
    "50% of plants with pods, siliques or fruits", "Colour-change maturity", "First harvest",
    "Last harvest", "First female flower emergence", "First commercial-stage harvest"), " (days after sowing)"))
  assert(!anyNA(cols) && all(vapply(events$support, function(n) all(n %in% c(0L, 3L)), TRUE)),
    "Unrecognized developmental event or bed support in the entry cards.")
  short <- c(short, "First female flower", "First commercial harvest")[cols]
  order <- order(match(cols, c(1, 7, 2, 3, 4, 5, 8, 6)))
  events <- events[order, ]
  table <- data.frame(Setting = paste("Season", env$season, "·", env$location))
  for (i in seq_len(nrow(events))) {
    value <- events$medians[[i]]
    table[[short[order][i]]] <- ifelse(is.na(value), "Date not requested", entry_day(value))
  }
  note <- paste("Days after sowing. Each value is the median of three beds for the named site and season.",
    if (3L %in% cols) "Fruiting refers to pods, siliques or fruits on 50% of plants." else "",
    if (4L %in% cols) "Maturity refers to colour change in over 50% of plants." else "")
  paste0('<div class="entry-calendar"><div class="mobile-note" aria-hidden="true"><h5>', esc(title),
    '</h5><p class="note">', esc(note), '</p></div>', report_table(table, esc(title), note = note),
    '<p class="note mobile-note">Scroll the calendar horizontally to see all events.</p></div>')
}

entry_summary_rows <- function(e, z, a, g, env) {
  quantitative <- do.call(rbind, lapply(seq_len(nrow(z)), function(i) data.frame(
    record_type = if (z$mode[i] == "batch") "Nursery batch value" else "Field setting median",
    season = env$season, site = env$location, trait = z$trait[i], measurement_basis = z$basis[i],
    observed_units = z$support[[i]], value = z$medians[[i]], lowest = if (z$mode[i] == "batch") NA_real_ else z$lows[[i]],
    highest = if (z$mode[i] == "batch") NA_real_ else z$highs[[i]], response = "", beds_with_response = NA_integer_)))
  by_setting <- split(a, with(a, key(question, season, location)))
  qualitative <- do.call(rbind, lapply(by_setting, function(w) {
    counts <- table(w$state)
    data.frame(record_type = "Field descriptor count", season = w$season[1], site = w$location[1],
      trait = w$descriptor[1], measurement_basis = paste("Bed responses · comparable questionnaire seasons", w$choice_period[1]),
      observed_units = nrow(w), value = NA_real_, lowest = NA_real_, highest = NA_real_,
      response = names(counts), beds_with_response = as.integer(counts))
  }))
  nursery_counts <- do.call(rbind, Map(function(metric, values) data.frame(
    record_type = "Nursery batch value", season = g$season, site = g$location,
    trait = metric, measurement_basis = "One nursery batch per setting", observed_units = 1L,
    value = values, lowest = NA_real_, highest = NA_real_, response = "", beds_with_response = NA_integer_),
    c("Seeds sown", "Seeds germinated by last count"), list(g$seeds_sown, g$final_recorded_germinated)))
  values <- rbind(quantitative, qualitative, nursery_counts)
  cbind(entry_id = e$entry_id, entry_name = e$entry_name, crop = public_crop(e$species_group), values)
}

entry_catalogue <- function(design, estimates, descriptors, env) {
  entries <- design$entries
  crops <- unique(entries$species_group)
  a <- do.call(rbind, lapply(descriptors, `[[`, "answers"))
  assert(!anyDuplicated(key(a$bed_id, a$question)), "Descriptor rows are duplicated in the entry cards.")
  full <- Filter(function(x) length(x$seasons) == 3L && nrow(x$matches) > 0L, descriptors)
  origin <- ifelse(grepl(" GBK [0-9]", entries$entry_name), "Genebank accession code recorded",
    "Recorded entry name")
  intros <- c(
    "African Nightshade" = "The two entries can be compared for spines, leaf blade lobing and colour, canopy, branches, fruit dimensions and flavour, and the recorded harvest window.",
    Amaranth = "The 13 entries have growth and branching descriptors, inflorescence records, and seed shattering and colour. The questionnaire omits the Fruit assessment for this crop.",
    Cowpea = "The four entries have growth, leaf and flower descriptors, pod dimensions, counts per plant and peduncle, and seed shape and eye colour.",
    Crotalaria = "The four entries have stem, leaf and flower descriptors, pod geometry and shattering scores. Pods per plant and seeds per sampled pod come from separate samples.",
    "Ethiopian kales" = "One entry represents Ethiopian kales. Its profile describes variation across settings and includes lodging, canopy, inflorescence, silique and seed measurements.",
    "Jute mallow" = "The seven entries have stem, leaf and fruit descriptors. Leaf dimensions and plant height and breadth were requested at 50% flowering.",
    Pumpkin = "The five entries have growth and tendril descriptors, vine architecture, fruit set and a nested fruit-to-seed sample. The first flowering date refers to the first female flower.",
    "Spider plant" = "The three entries have plant type, leaf, stem and flower descriptors, plant height and seed traits. The dedicated Pod measurements start in Season 2.")
  key_descriptors <- list(
    "African Nightshade" = c("spines", "leaf_blade_lobes", "fruit_color_phy_ripe"),
    Amaranth = c("branching_index", "stalk_color", "seed_color"),
    Cowpea = c("growth_habit", "leaf_shape", "eye_color"),
    Crotalaria = c("leaf_shape", "pod_shattering", "seed_color"),
    "Ethiopian kales" = c("lodging", "flower_branching_habit", "stalk_color"),
    "Jute mallow" = c("stem_color", "leaf_color", "fruit_shape"),
    Pumpkin = c("growth_habit", "fruit_set", "flesh_texture"),
    "Spider plant" = c("plant_type", "pod_shattering", "seed_color"))
  key_reproductive <- c(
    "African Nightshade" = "^(Fruit (length |breadth |mass)|Fruits per plant)",
    Amaranth = "^Inflorescence stalk length",
    Cowpea = "^(Pod length|Pods per plant|Pods per peduncle)",
    Crotalaria = "^(Pod length|Pods per plant|Seeds counted per pod)",
    "Ethiopian kales" = "^(Silique (length |breadth )|Seeds counted per silique)",
    "Jute mallow" = "^Fruit (length |mass)",
    Pumpkin = "^(Fruit (length |breadth |mass)|Seeds counted per fruit|Pumpkin seed length \\()",
    "Spider plant" = "^(Pod length|Fruit/Silique block length)")
  caveats <- c(
    "African Nightshade" = 'The <a href="#ripe-colour-basis">ripe-fruit colour choices expanded</a> in Season 2.',
    Amaranth = 'The <a href="#stalk-source-note">Season 1 direct stalk records</a> and later stalk means have separate measurement bases.',
    Cowpea = 'The <a href="#cowpea-eye-choices">seed eye-colour choices changed</a> after Season 1.',
    Crotalaria = 'The pod counts per plant and seed counts per pod refer to different sample sets.',
    "Ethiopian kales" = 'The Season 2 Emmaloba <a href="#kale-breadth-note">narrow leaf breadths</a> and the <a href="#stalk-source-note">direct Season 1 stalk lengths</a> are retained as recorded.',
    "Jute mallow" = 'The seasonal questionnaires request leaf dimensions and plant height and breadth at 50% flowering.',
    Pumpkin = 'Season 1 vine and seed dimensions use <a href="#architecture-pumpkin">direct vine records</a> and <a href="#pumpkin-seed-profiles">direct fruit-level seed dimensions</a>. Later seasons use individual plant and seed measurements.',
    "Spider plant" = 'The <a href="#spider-length-source-note">Fruit/Silique block and the dedicated Pod block</a> are separate series. The Pod block begins in Season 2.')
  individual <- c(
    Livokoi = 'The <a href="#nursery-onset-note">Essunza Season 1 onset</a> is Day 3 from the daily counts.',
    Wakamba = 'One Essunza Season 3 bed recorded <a href="#wakamba-maturity">maturity on Day 455</a>.',
    "Mtere 010983" = 'The <a href="#extra-leaf-record">verified extra leaf row</a> was excluded before summarizing the Season 2 Essunza bed.',
    "Red stem JM" = 'One narrow canopy measurement affects the <a href="#architecture-narrow-canopy">height-to-breadth ratio</a>.',
    "Cucurbita pepo GBK 054190M1" = 'The Season 3 Essunza fruit with <a href="#pumpkin-low-seed-count">10 recorded seeds</a> contributes to the summary.')
  bins <- lapply(seq_len(nrow(entries)), function(i) {
    e <- entries[i, ]
    crop <- e$species_group
    z <- estimates[estimates$species_group == crop & estimates$entry_name == e$entry_name, ]
    states <- a[a$species_group == crop & a$entry_name == e$entry_name, ]
    b <- design$beds[design$beds$entry_id == e$entry_id, ]
    g <- design$batches[design$batches$entry_id == e$entry_id, ]
    g <- g[match(key(env$season, env$location), key(g$season, g$location)), ]
    stages <- design$assessments[design$assessments$bed_id %in% b$bed_id, ]
    field <- tabulate(match(key(b$season, b$location), key(env$season, env$location)), nrow(env))
    stage_count <- vapply(env$season, function(s) sum(stages$present[stages$bed_id %in% b$bed_id[b$season == s]]) / sum(b$season == s), 0)
    assert(nrow(g) == 6L && !anyNA(g$batch_id) && all(field == 3L) && all(stage_count %in% 4:5) &&
      !anyDuplicated(z[c("trait", "basis")]) && nrow(states) > 0L, "Incomplete or ambiguous entry card inputs.")
    title <- paste0(e$entry_label, " (", public_crop(crop), ")")
    label <- sub("^([^ ]+ [^ ]+) (GBK .*)$", "<i>\\1</i> \\2", esc(e$entry_label))
    highlights <- states[states$question %in% key_descriptors[[crop]], ]
    morphology <- z[grepl("^(Sampled leaf|Plant height|Canopy breadth|Primary branches|Main vine|Laterals)", z$trait), ]
    repro <- z[grepl(key_reproductive[[crop]], z$trait) | z$trait == "Mass of 1,000 seeds (g)", ]
    events <- z[z$basis == "Recorded bed date relative to sowing", ]
    flower <- events$medians[[grep("^First (female )?flower emergence", events$trait)]]
    set_text <- function(index) paste(paste0(env$location[index], " (Season ", env$season[index], ")"), collapse = ", ")
    candidates <- Filter(function(x) x$crop == crop && e$entry_name %in% x$matches$Entry, full)
    distinctive <- vapply(candidates, function(x) paste0(x$label, " “", x$matches$Response[match(e$entry_name, x$matches$Entry)],
      "” (18 of 18 beds here, 0 of ", x$n - 18L, " on the other entries)"), "")
    tiles <- vapply(seq_len(nrow(g)), function(j) paste0('<div class="entry-setting" style="--season:', g$season[j],
      ';--site:', match(g$location[j], names(design$sites)), '"><strong>Season ', g$season[j],
      ' · ', esc(g$location[j]), '</strong><small>', field[j], ' beds · ', stage_count[j],
      ' assessments per bed · 1 batch</small><div class="entry-bar" aria-hidden="true"><span style="width:',
      100 * g$final_recorded_fraction[j], '%"></span></div><b>', pct(g$final_recorded_fraction[j]), '</b> · ',
      g$final_recorded_germinated[j], ' of ', g$seeds_sown[j], ' seeds',
      '<small>First germination Day ', g$first_positive_curve_day[j],
      ' · Last Day ', g$last_positive_curve_day[j], '</small></div>'), "")
    extra <- individual[e$entry_name]
    if (crop == "Cowpea") extra <- c(extra, 'The exact earlier Season 1 nursery form version is unresolved for four cowpea batches. The <a href="#evidence">questionnaire evidence</a> explains that limit.')
    links <- paste0('<p class="entry-links"><a href="#', if (e$entry_name == "Livokoi") "nursery-example" else
      paste0("nursery-profile-", e$entry_id), '">Daily nursery counts</a>',
      '<a href="#', if (e$entry_name == "Pumpkin A") "pumpkin-timing-calendar" else paste0("timing-profile-", e$entry_id),
      '">Bed dates and calendar</a><a href="#setting-profile-', e$entry_id,
      '">All six-setting trait rows</a>',
      '<a class="entry-download" href="tlv_entry_summaries.csv">Machine-readable summaries (CSV; filter by catalogue ID)</a></p>')
    card <- paste0('<article class="entry-card" id="profile-', e$entry_id, '"><h4>', label, '</h4>',
      '<div class="entry-meta"><span>', esc(public_crop(crop)), '</span><span>Catalogue ID <code>', esc(e$entry_id),
      '</code></span><span>Form name: ', esc(e$entry_name), '</span><span>', origin[i],
      ' · Collection locality and seed-lot IDs unavailable</span></div>',
      '<h5>Study coverage and nursery germination</h5><div class="entry-settings">', join(tiles), '</div>',
      '<p class="note">Bars show the share of seeds sown that had germinated by the last recorded count in each batch. Days start at sowing.</p>',
      entry_identity(highlights, paste(title, "· Selected descriptor responses")),
      '<div class="entry-two">', entry_measurements(morphology, paste(title, "· Leaf and architecture")),
      entry_measurements(repro, paste(title, "· Reproductive and seed traits")), '</div>',
      '<p class="note">The median and range summarize the available site-season values. Each field setting value is the median of the measured beds. Measurement bases appear beneath each trait.</p>',
      entry_calendar(events, env, paste(title, "· Developmental calendar")),
      '<div class="entry-evidence"><p><b>Reading this profile.</b> The median day of ',
      if (crop == "Pumpkin") 'first female flowering ' else 'first flowering ', 'ranged from Day ', min(flower),
      ' at ', esc(set_text(which(flower == min(flower)))),
      ' to Day ', max(flower), ' at ', esc(set_text(which(flower == max(flower)))), '. ', caveats[[crop]], '</p>',
      if (length(distinctive)) paste0('<p><b>Distinguishing responses in this collection.</b> ', esc(paste(distinctive, collapse = ". ")), '.</p>') else "",
      if (any(!is.na(extra))) paste0('<p>', paste(extra[!is.na(extra)], collapse = " "), '</p>') else "", '</div>',
      disclosure(paste("All observed descriptor responses for", e$entry_label),
        entry_identity(states, paste(title, "· All recorded descriptor responses"))), links, '</article>')
    index <- c(public_crop(crop), e$entry_label, origin[i],
      paste(pct(min(g$final_recorded_fraction)), "to", pct(max(g$final_recorded_fraction))),
      paste(min(flower), "to", max(flower)),
      entry_day(median(z$medians[[which(z$trait == "Mass of 1,000 seeds (g)")]])))
    list(card = card, index = index, rows = entry_summary_rows(e, z, states, g, env),
      search = paste(c(e$entry_id, e$entry_name, origin[i],
      unique(states$descriptor), unique(states$state), unique(z$trait)), collapse = " "))
  })
  index <- as.data.frame(do.call(rbind, lapply(bins, `[[`, "index")), stringsAsFactors = FALSE)
  names(index) <- c("Crop", "Entry", "Identity record", "Germination by last count", "First flowering (days)",
    "Mass of 1,000 seeds (g)")
  cells <- matrix(esc(as.matrix(index)), nrow(index))
  cells[, 2] <- paste0('<a href="#profile-', entries$entry_id, '">', cells[, 2], '</a>',
    '<span hidden>', esc(vapply(bins, `[[`, "", "search")), '</span>')
  crop_ids <- paste0("entry-crop-", seq_along(crops))
  filters <- paste0('<div class="entry-tools" hidden><label>Search entries or traits<input type="search" id="entry-query" placeholder="e.g. Twining or GBK"></label>',
    '<label>Crop<select id="entry-crop-filter"><option value="">All crops</option>',
    join(paste0('<option>', esc(public_crop(crops)), '</option>')), '</select></label><span id="entry-count" role="status"></span></div>')
  cards <- lapply(seq_along(crops), function(i) {
    list <- bins[entries$species_group == crops[i]]
    paste0('<div class="entry-crop" id="', crop_ids[i], '"><h3>', esc(public_crop(crops[i])), ' · ',
      length(list), if (length(list) == 1L) ' entry' else ' entries', '</h3><p>', esc(intros[[crops[i]]]),
      '</p>', join(lapply(list, `[[`, "card")), '</div>')
  })
  index_note <- paste("Germination and flowering columns show the lowest to highest across six settings.",
    "Germination uses one batch per setting. Flowering uses medians of three beds and refers to the first female flower in pumpkin.",
    "Seed mass is the median of six setting medians. Days are counted from sowing.")
  html <- paste0('<section id="entry-catalogue"><span class="tag">11 · Entry catalogue and comparison index</span>',
    '<h2>Profiles for all 39 entries</h2><p>Use the comparison index to find an entry or search for a recorded response. ',
    'Each profile brings together nursery records, field measurements and descriptor counts from Emmaloba and Essunza over three seasons. ',
    'GBK codes identify genebank accessions. Collection locality and physical seed-lot IDs are unavailable in the entry register.</p>',
    '<p class="note"><a class="entry-download" href="tlv_entry_summaries.csv">Machine-readable setting summaries and descriptor counts (CSV)</a>. ',
    'The catalogue ID connects each row to its profile. Rows with zero observed units mark settings with no estimate for that measurement basis.</p>',
    '<nav class="entry-crop-links" aria-label="Jump to a crop">', join(paste0('<a href="#', crop_ids, '">',
      esc(public_crop(crops)), '</a>')), '</nav>', filters, '<div class="entry-index">',
    '<div class="mobile-note" aria-hidden="true"><b>Table 13 · Compare entries across the observed settings</b><p class="note">',
    esc(index_note), ' Scroll horizontally to see all measures.</p></div>',
    report_table(index, "Table 13 · Compare entries across the observed settings", "entry-comparison", cells,
      note = index_note), '</div>',
    '<div class="print-note entry-print-crops"><h3>What each crop profile covers</h3>',
    join(paste0('<p><b>', esc(public_crop(crops)), '.</b> ', esc(intros[crops]), '</p>')), '</div>',
    join(cards), '</section>',
    '<script>(()=>{const q=document.querySelector("#entry-query"), c=document.querySelector("#entry-crop-filter");',
    'const rows=[...document.querySelectorAll("#entry-comparison tbody tr")], count=document.querySelector("#entry-count");',
    'function filter(){const terms=q.value.toLowerCase().trim().split(/\\s+/);let n=0;for(const row of rows){',
    'row.hidden=(c.value!==""&&row.cells[0].textContent!==c.value)||!terms.every(t=>row.textContent.toLowerCase().includes(t));',
    'if(!row.hidden)n++;}count.textContent=n+" of "+rows.length+" entries";}',
    'q.closest(".entry-tools").hidden=false;q.addEventListener("input",filter);c.addEventListener("change",filter);filter();',
    'function reveal(){const target=document.getElementById(location.hash.slice(1));if(!target)return;',
    'let changed=false;for(let node=target;node;node=node.parentElement){if(node.tagName==="DETAILS"&&!node.open){node.open=true;changed=true;}}',
    'if(changed)target.scrollIntoView();}addEventListener("hashchange",reveal);reveal();})();</script>')
  list(html = html, rows = do.call(rbind, lapply(bins, `[[`, "rows")))
}

future_evaluation_section <- function(design, version) {
  evidence <- data.frame(
    Question = c("Recognising entries", "Flowering across settings", "Nursery establishment",
      "Harvestable leaf production", "Seed conservation and multiplication",
      "Food composition and acceptance", "Repeatable field measurements"),
    `What this study shows and its limits` = c(
      'Elanda’s Twining growth habit and Black seed colour and Tall broad leaves’ Upright plant type distinguished these entries in the evaluated collection. Use them as documented comparison points for repeat characterisation. <a href="#consistency-distinguishing">Distinguishing response counts</a>.',
      'All 13 amaranth entries first flowered earlier at Emmaloba in Season 1 and earlier at Essunza in Season 2. All three spider plant entries first flowered earlier at Emmaloba in each season. <a href="#consistency-flowering">Flowering trajectories</a>.',
      'The daily counts describe recorded germination extent and timing through each batch’s last recorded count. Each entry contributes one batch per site and season. <a href="#nursery-atlas">Batch curves and counts</a>.',
      'Leaf dimensions, canopy and recorded developmental dates describe form and timing. They help define when and what to measure in a harvest trial. <a href="#leaf-profiles">Leaf geometry</a> and <a href="#architecture-profiles">plant architecture</a>.',
      'Seed counts per sampled organ and the mass of 1,000 seeds describe distinct seed traits. The entry register preserves source names and genebank codes where recorded. Collection locality and physical seed-lot IDs are unavailable in the register. <a href="#seed-bearing-counts">Organ counts</a>, <a href="#seed-mass-figure">seed mass</a> and <a href="#entries">entry register</a>.',
      'The Fruit and Post-harvest sections record flavour and flesh moisture as categories. Nutrient composition, laboratory moisture and consumer acceptance require their own measurements. <a href="#reproductive-descriptors">Reproductive scores</a> and <a href="#seed-identity">seed and flesh descriptors</a>.',
      'Sample depth, stage definitions, measurement protocols and available response choices determine which values can be compared. The profiles keep these differences visible. <a href="#sampling">Sampling and measurement basis</a> and <a href="#consistency-profiles">six-setting profiles</a>.'),
    `What a future study could measure or test` = c(
      'An independent study could test whether the responses distinguish the same entries elsewhere. Observers would use the same choices at a defined growth stage and record where they agree.',
      'A field trial could grow the same tracked seed lots across additional sites and seasons. Records of weather, soil, sowing and management would help explain flowering differences.',
      'A nursery trial could use several batches per seed lot and track all days through a fixed end date, including days with zero new germination. A viability test could assess seeds that remain ungerminated.',
      'A harvest trial could measure fresh marketable leaf mass per bed and per unit area at each cut. Records of stand density, harvest stage and intervals would support comparisons.',
      'A seed multiplication study could track collection and parent lots, weigh cleaned seed yield per bed, and record moisture at weighing. Germination and viability tests could compare the lots.',
      'Food composition studies could measure nutrients in edible tissues at comparable harvest stages on a specified fresh- or dry-mass basis. An acceptance study could compare participant ratings of coded, identically prepared samples.',
      'A repeat study could use fixed units and sampling stages, label the sampled organs, and keep the questionnaire version with each assessment. Targeted remeasurement could check unusual values.'),
    check.names = FALSE, stringsAsFactors = FALSE)
  table_cells <- cbind(esc(evidence[[1]]), evidence[[2]], esc(evidence[[3]]))
  cards <- vapply(seq_len(nrow(evidence)), function(i)
    paste0('<article class="use-study-card"><h4>', table_cells[i, 1], '</h4>',
      '<b>', esc(names(evidence)[2]), '</b><p>', table_cells[i, 2], '</p>',
      '<b>', esc(names(evidence)[3]), '</b><p>', table_cells[i, 3], '</p></article>'), "")
  methods <- data.frame(
    `Observation unit` = c("Study setting", "Nursery batch", "Field bed", "Sample within a bed"),
    `How the catalogue summarises it` = c(
      "One site in one season. The six-setting summaries weight the supported settings equally and show how many contribute.",
      "One batch per entry and setting. Percentages divide the final recorded germinants by the seeds sown in that batch. Timing uses the daily count series and days after sowing.",
      "Three beds per entry and setting, one per block, with new randomization each season. Field setting summaries use the median of supported bed values. A descriptor count uses beds with a valid answer for that questionnaire.",
      "Leaves, plants, stalks, fruits and seeds describe variation within their sampling unit. Repeated measurements are summarised at bed level. Later-season pumpkin seed means give sampled fruits equal weight."),
    check.names = FALSE)
  paste0('<section id="future-evaluation"><span class="tag">12 · Use, limits and future evaluation</span>',
    '<h2>What can this collection inform?</h2>',
    '<p class="lede">The catalogue records the characteristics of ', fmt(nrow(design$entries)), ' entries in six observed settings at Emmaloba and Essunza. ',
    'It provides a baseline for recharacterising material, planning conservation and regeneration, and choosing outcomes for follow-up trials.</p>',
    '<div class="use-leads">',
    '<article><h4>Recognise a documented combination</h4><p>Elanda recorded Twining growth habit and Black seed colour in all 18 beds. ',
    'Each response occurred on zero of the other 54 cowpea beds. <a href="#consistency-distinguishing">See the counts</a>.</p></article>',
    '<article><h4>Check how widely a result holds</h4><p>The Ethiopian kale entry’s first-flowering range was 48 days across six settings and 8 days across the five most similar settings. ',
    '<a href="#consistency-responsiveness">See the setting sensitivity</a>.</p></article>',
    '<article><h4>Choose evidence for the decision</h4><p>Entry profiles connect nursery, field and seed observations through the same entry ID. ',
    'Selection for yield, nutrition, acceptance or seed multiplication requires measurements of those outcomes. <a href="#entry-comparison">Compare profiles</a>.</p></article></div>',
    '<p>The two sites were deliberately selected, and seed was regenerated across seasons. Site and season contrasts describe the conditions and material evaluated together. ',
    'The study has no measured weather or soil covariates or physical seed-lot IDs to separate those influences.</p>',
    '<h3 id="evidence-to-next-study">Questions for future studies</h3>',
    '<p>The final column suggests new studies that would collect their own data.</p>',
    '<div class="use-matrix">', report_table(evidence, "Table 14 · Study findings, limits and future research",
      id = "evaluation-matrix", cells = table_cells), '</div>',
    '<div class="use-study-cards"><p class="note"><b>Table 14 · Study findings, limits and future research</b></p>', join(cards), '</div>',
    '<div id="evaluation-appendices"><h3>Methods, uncertainty and data use</h3>',
    '<div class="use-methods">', report_table(methods, "Observation units and summary rules", id = "evaluation-methods",
      note = paste(fmt(nrow(design$beds)), "field beds and", fmt(nrow(design$batches)), "nursery batches.",
        "The evidence chapter details crop, season and sampling exceptions.")), '</div>',
    '<p>A bed span shows the lowest and highest observed bed values within one setting. The flowering sensitivity display shows how much the observed range can shrink when one setting is omitted. ',
    'Both are descriptive summaries. The <a href="#nursery-entry-comparison">focused nursery comparisons</a> give their own model-based intervals and adjustment rules.</p>',
    '<h4>Source records that need careful reading</h4><ul class="use-cautions">',
    '<li><a href="#stalk-source-note">Season 1 stalk lengths</a>, <a href="#architecture-pumpkin">pumpkin vine and lateral records</a> and ',
    '<a href="#pumpkin-seed-geometry">pumpkin seed dimensions</a> have a different recording basis from later repeats. ',
    'The <a href="#spider-length-source-note">spider plant length records</a> also distinguish two separate question blocks.</li>',
    '<li><a href="#kale-breadth-note">Ethiopian kale breadths</a>, the <a href="#wakamba-maturity">Day 455 Wakamba maturity date</a> and ',
    'the <a href="#pumpkin-low-seed-count">pumpkin fruit recorded with ten seeds</a> remain in their respective summaries. ',
    'The linked notes show how these readings affect interpretation. The <a href="#pumpkin-sex-note">pumpkin sex category</a> preserves the selected form response. Its biological interpretation requires field confirmation.</li>',
    '<li>Questionnaire options changed for some <a href="#consistency-descriptors">colour and seed descriptors</a>. Compare complete response combinations only within periods with the same offered choices. ',
    'A recurring response in this collection supports follow-up identification checks. Genetic identity and seed purity require independent evidence.</li></ul>',
    '<h4>Dictionary and linked tables</h4><p>The study data dictionary describes variable meaning, units, allowed responses, applicability and derived values. ',
    'Use <a href="#traits">trait coverage</a> and <a href="#record-reconciliation">record reconciliation</a> to interpret the measurement basis and the retained records.</p>',
    '<p>The <a href="tlv_entry_summaries.csv">machine-readable entry summaries</a> use catalogue ID, site and season to link to the profiles. ',
    'Field rows give bed counts, medians and observed spans. Nursery rows give batch values. Descriptor rows give the response, number of beds with that response and total beds answering. ',
    'Zero contributing units identify a setting without an estimate for the stated measurement basis.</p>',
    '<h4>Source and release record</h4><p>Study dataset version ', esc(version),
    ' links the collection, seasonal questionnaires and choice lists to the measurement definitions and reported summaries. ',
    'The <a href="#record-reconciliation">source notes</a> record the limit on verifying the earlier form used for four Season 1 cowpea nursery submissions. ',
    'The written report and searchable companion use the same versioned results. Cite the study dataset version when reusing the summaries.</p></div></section>')
}

main <- function() {
  load_project_library()
  invisible(Sys.setlocale("LC_CTYPE", if (.Platform$OS.type == "windows") ".UTF-8" else "C.UTF-8"))
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  check_freeze(release)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  p <- readRDS("data/interim/tlv_processing_record.rds")
  design <- assemble_design(d)
  env <- expand.grid(location = names(design$sites), season = 1:3, stringsAsFactors = FALSE)
  estimates <- consistency_estimates(consistency_records(d, design), env)
  descriptors <- consistency_descriptors(d, p, design)
  catalogue <- entry_catalogue(design, estimates, descriptors, env)
  html <- c('<!doctype html><html lang="en"><head><meta charset="utf-8">',
    '<meta name="viewport" content="width=device-width, initial-scale=1">',
    '<title>Traditional leafy vegetables in Vihiga County · Characterization catalogue</title>',
    paste0("<style>", catalogue_style, "</style></head><body><main>"),
    '<header><span class="eyebrow">Characterization catalogue · Vihiga County, Kenya</span>',
    '<h1>Multi-season characterization of traditional leafy vegetables in Vihiga County, Kenya</h1>',
    '<div class="subtitle">Establishment, phenology, morphology, reproductive characteristics, and seed traits</div>',
    paste0('<p class="note print-note">Study dataset version ', esc(release$freeze$version), '</p>'),
    '<nav aria-label="Contents"><a href="#collection">01 · Study and collection atlas</a>',
    '<a href="#evidence">02 · Evidence and coverage</a>',
    '<a href="#nursery">03 · Nursery germination</a>',
    '<a href="#vegetative">04 · Vegetative identity</a>',
    '<a href="#leaf-geometry">05 · Leaf geometry and within-bed diversity</a>',
    '<a href="#developmental-timing">06 · Flowering and developmental timing</a>',
    '<a href="#plant-architecture">07 · Plant architecture</a>',
    '<a href="#reproductive-phenotype">08 · Reproductive phenotype</a>',
    '<a href="#fruit-to-seed">09 · Fruit-to-seed and seed identity</a>',
    '<a href="#observed-consistency">10 · Consistency across observed environments</a>',
    '<a href="#entry-catalogue">11 · Entry catalogue and comparison index</a>',
    '<a href="#future-evaluation">12 · Use, limits and future evaluation</a></nav></header>',
    '<details class="screen-note"><summary>Find the full charts and records by chapter</summary>',
    '<ul><li><a href="#calendar">C01 · Study sites and sowing calendar</a> and <a href="#entries">all 39 entries</a></li>',
    '<li><a href="#coverage">C02 · Entry and site-season coverage</a> and <a href="#sampling">sampling and measurement basis</a></li>',
    '<li><a href="#nursery-atlas">C03 · All 234 nursery batches</a> and <a href="#nursery-site-comparison">matched site comparisons</a></li>',
    '<li><a href="#vegetative-profiles">C04 · Descriptor charts and exact frequencies by crop</a></li>',
    '<li><a href="#leaf-profiles">C05 · Leaf geometry plots and statistics for all entries</a></li>',
    '<li><a href="#amaranth-flowering-shifts">C06 · Site differences in first flowering</a>, <a href="#timing-profiles">all entry calendars</a> and <a href="#stalk-length">stalk lengths by measurement basis</a></li>',
    '<li><a href="#architecture-pumpkin">C07 · Pumpkin values across all three seasons</a> and <a href="#architecture-profiles">all eligible entry profiles</a></li>',
    '<li><a href="#reproductive-descriptor-profiles">C08 · Reproductive descriptor charts and frequencies</a> and <a href="#reproductive-profiles">measured entry profiles</a></li>',
    '<li><a href="#seed-unit-profiles">C09 · Exact organ counts</a>, <a href="#pumpkin-seed-profiles">pumpkin fruit and seed records</a>, ',
    '<a href="#seed-mass-profiles">seed mass</a> and <a href="#seed-descriptor-profiles">seed identity</a></li>',
    '<li><a href="#consistency-profiles">C10 · Six-setting estimates for all 39 entries</a> and <a href="#consistency-descriptors">descriptor agreement</a></li></ul></details>',
    collection_section(design), evidence_section(d, p, design), nursery_section(d, design),
    vegetative_section(d, p, design), leaf_geometry_section(d, design),
    developmental_section(d, p, design), architecture_section(d, design), reproductive_section(d, p, design),
    seed_section(d, p, design), consistency_section(design, estimates, descriptors, env),
    catalogue$html, future_evaluation_section(design, release$freeze$version),
    paste0('<footer>Study dataset version ', esc(release$freeze$version), '</footer></main></body></html>'))
  path <- "outputs/catalogue/tlv_catalogue.html"
  dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
  draft <- tempfile(tmpdir = dirname(path), fileext = ".html")
  draft_csv <- tempfile(tmpdir = dirname(path), fileext = ".csv")
  on.exit(unlink(c(draft, draft_csv)), add = TRUE)
  con <- textConnection("csv", "w", local = TRUE)
  utils::write.csv(catalogue$rows, con, row.names = FALSE, na = "")
  close(con)
  csv[1] <- paste0("\ufeff", csv[1])
  writeLines(enc2utf8(csv), draft_csv, useBytes = TRUE)
  writeLines(enc2utf8(html), draft, useBytes = TRUE)
  assert(file.rename(draft_csv, file.path(dirname(path), "tlv_entry_summaries.csv")),
    "Could not replace the catalogue entry summaries.")
  assert(file.rename(draft, path), "Could not replace the catalogue output.")
  cat("Generated ", path, " from scientific freeze ", release$freeze$version, ".\n", sep = "")
}

catalogue_build_dir <- function() {
  path <- Sys.getenv("TLV_CATALOGUE_BUILD")
  assert(grepl("^(/|[A-Za-z]:[/\\\\])", path) && dir.exists(path),
         "Set TLV_CATALOGUE_BUILD to an existing absolute working directory outside outputs.")
  resolved <- normalizePath(path, winslash = "/", mustWork = TRUE)
  build_prefix <- paste0(sub("/+$", "", tolower(resolved)), "/")
  delivery_prefix <- paste0(tolower(normalizePath("outputs", winslash = "/", mustWork = TRUE)), "/")
  assert(!startsWith(build_prefix, delivery_prefix) && !startsWith(delivery_prefix, build_prefix),
         "TLV_CATALOGUE_BUILD must be separate from outputs.")
  resolved
}

catalogue_germination_evidence <- function() {
  load_project_library()
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  check_freeze(release)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  design <- assemble_design(d)
  nursery_series(d, design)
  target <- catalogue_build_dir()
  jsonlite::write_json(list(freeze = release$freeze$version, batches = design$batches,
    days = d$germination_days, model = nursery_comparisons(design$batches, design, structured = TRUE)),
    file.path(target, "germination-evidence.json"), digits = NA, auto_unbox = TRUE, na = "null")
}

catalogue_vegetative_evidence <- function() {
  load_project_library()
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  check_freeze(release)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  p <- readRDS("data/interim/tlv_processing_record.rds")
  design <- assemble_design(d)
  veg <- field_descriptor_data(d, p, design, "vegetative")
  leaf <- leaf_data(d, design)
  crops <- unique(design$entries$species_group)
  b <- leaf$beds
  measures <- unname(leaf$measures)
  settings <- do.call(rbind, lapply(split(b, with(b, key(entry_id, season, location))), function(z) {
    row <- z[1, c("species_group", "entry_name", "entry_id", "season", "location")]
    row$bed_n <- nrow(z)
    for (m in measures) {
      values <- z[[paste0(m, "_mean")]]
      row[[paste0(m, "_median")]] <- median(values)
      row[[paste0(m, "_min")]] <- min(values)
      row[[paste0(m, "_max")]] <- max(values)
      row[[paste0(m, "_median_within_iqr")]] <- median(z[[paste0(m, "_iqr")]])
    }
    row
  }))
  narrow <- with(leaf$samples, species_group == "Ethiopian kales" & season == 2L & location == "Emmaloba")
  assert(sum(narrow) == 30L, "Expected the three source-matched kale beds.")
  selected <- d$choice_availability[d$choice_availability$question %in% names(veg$labels), ]
  out <- list(freeze = release$freeze$version,
    entries = design$entries, labels = as.list(veg$labels), multiselect = I(veg$multi),
    availability = selected, answers = veg$answers, patterns = vegetative_patterns(veg$answers),
    organs = setNames(lapply(crops, leaf_organ), crops), measures = as.list(leaf$measures),
    samples = leaf$samples, beds = b, settings = settings,
    partition = leaf_partition(leaf$samples, leaf$measures),
    kale_sensitivity = leaf_partition(leaf$samples[leaf$samples$species_group == "Ethiopian kales" & !narrow, ], leaf$measures))
  target <- catalogue_build_dir()
  jsonlite::write_json(out, file.path(target, "vegetative-evidence.json"), digits = NA,
    auto_unbox = TRUE, na = "null")
}

catalogue_inflorescence_evidence <- function() {
  load_project_library()
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  check_freeze(release)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  p <- readRDS("data/interim/tlv_processing_record.rds")
  design <- assemble_design(d)
  floral <- field_descriptor_data(d, p, design, "inflorescence")
  floral$answers$selected <- lapply(floral$answers$selected, I)
  metrics <- c("date_first_flower_das", "date_50_flowering_das", "first_to_50_flowering_days")
  dates <- c("sowing_date", "date_first_flower", "date_50_flowering")
  identity <- c("species_group", "entry_name", "entry_id", "season", "location")
  b <- timing_data(d, design)$beds[, c(identity, "bed_id", "batch_id", "block", dates, metrics)]
  settings <- do.call(rbind, lapply(split(b, with(b, key(entry_id, season, location))), function(z) {
    row <- z[1, identity]
    for (m in metrics) {
      values <- z[[m]][!is.na(z[[m]])]
      row[[paste0(m, "_n")]] <- length(values)
      row[[paste0(m, "_median")]] <- if (length(values)) median(values) else NA_real_
      row[[paste0(m, "_min")]] <- if (length(values)) min(values) else NA_real_
      row[[paste0(m, "_max")]] <- if (length(values)) max(values) else NA_real_
    }
    row
  }))
  s <- d$stalk_summary
  stalk_settings <- do.call(rbind, lapply(split(s, with(s, key(entry_id, season, location))), function(z) {
    x <- z$stalk_length_cm_mean
    row <- z[1, c(identity, "measurement_basis")]
    row$n <- length(x)
    row$centre <- median(x)
    row$low <- min(x)
    row$high <- max(x)
    row$spread <- median(z$stalk_length_cm_iqr)
    row
  }))
  out <- list(freeze = release$freeze$version, entries = design$entries,
    labels = as.list(floral$labels), multiselect = I(floral$multi), answers = floral$answers,
    availability = d$choice_availability[d$choice_availability$question %in% names(floral$labels), ],
    beds = b, settings = settings, stalk_beds = s, stalk_samples = d$stalk_samples,
    stalk_settings = stalk_settings)
  target <- catalogue_build_dir()
  jsonlite::write_json(out, file.path(target, "inflorescence-evidence.json"),
    digits = NA, auto_unbox = TRUE, na = "null")
}

catalogue_fruit_evidence <- function() {
  load_project_library()
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  check_freeze(release)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  p <- readRDS("data/interim/tlv_processing_record.rds")
  design <- assemble_design(d)
  desc <- field_descriptor_data(d, p, design, "fruit")
  desc$answers$selected <- lapply(desc$answers$selected, I)
  timing <- timing_data(d, design)
  identity <- c("species_group", "entry_name", "entry_id", "season", "location", "bed_id", "block")
  dates <- c("sowing_date", timing$events)
  metrics <- c(paste0(timing$events[3:6], "_das"), names(timing$intervals)[-1])
  beds <- timing$beds[timing$beds$species_group != "Amaranth",
    c(identity, "batch_id", dates, metrics)]
  events <- do.call(rbind, lapply(metrics, function(m) {
    x <- beds[!is.na(beds[[m]]), identity]
    x$metric <- m
    x$value <- beds[[m]][!is.na(beds[[m]])]
    x
  }))
  measurements <- reproductive_data(d, design)
  measurements <- measurements[measurements$group != "seed_bearing_unit", ]
  vines <- architecture_data(d, design)$records
  vines <- vines[vines$species_group == "Pumpkin", ]
  vines <- data.frame(vines[identity], group = "vine", organ = "Plant", metric = vines$trait,
    label = vines$label, n = vines$n, value = vines$value, median = vines$median,
    sd = vines$sd, low = vines$low, high = vines$high, iqr = vines$iqr)
  measured <- rbind(measurements, vines)
  summarize <- function(rows, measured = FALSE) {
    keys <- if (measured) c("group", "metric") else "metric"
    split_key <- do.call(key, unname(as.list(rows[c("entry_id", "season", "location", keys)])))
    do.call(rbind, lapply(split(rows, split_key), function(z) {
      row <- z[1, c(identity[1:5], keys)]
      row$n_beds <- nrow(z)
      row$centre <- median(z$value)
      row$low <- min(z$value)
      row$high <- max(z$value)
      if (measured) {
        row$n_samples <- if (all(is.na(z$n))) NA_integer_ else sum(z$n)
        row$n_with_spread <- sum(!is.na(z$iqr))
        row$within <- if (row$n_with_spread) median(z$iqr, na.rm = TRUE) else NA_real_
      }
      row
    }))
  }
  out <- list(freeze = release$freeze$version, entries = design$entries,
    labels = as.list(desc$labels), multiselect = I(desc$multi), answers = desc$answers,
    availability = d$choice_availability[d$choice_availability$question %in% names(desc$labels), ],
    beds = beds, event_settings = summarize(events), measured = measured,
    measure_settings = summarize(measured, TRUE))
  target <- catalogue_build_dir()
  jsonlite::write_json(out, file.path(target, "fruit-evidence.json"), digits = NA,
    auto_unbox = TRUE, na = "null")
}

catalogue_seed_evidence <- function() {
  load_project_library()
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  check_freeze(release)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  p <- readRDS("data/interim/tlv_processing_record.rds")
  design <- assemble_design(d)
  desc <- field_descriptor_data(d, p, design, "seed")
  desc$answers$selected <- lapply(desc$answers$selected, I)
  a <- seed_data(d, design)
  architecture <- architecture_data(d, design)
  identity <- c("species_group", "entry_name", "entry_id", "season", "location", "bed_id", "block")
  bed_metric <- function(z, trait, group, n = z[[paste0(trait, "_n_valid")]]) {
    data.frame(z[identity], group = group, metric = trait, n = n,
      value = z[[paste0(trait, "_mean")]], iqr = z[[paste0(trait, "_iqr")]])
  }
  arch <- architecture$records[architecture$records$species_group != "Pumpkin", ]
  arch$group <- "architecture"
  arch$metric <- arch$trait
  count <- bed_metric(a$counts, "seeds_per_reproductive_unit", "seed_count")
  fruit_traits <- c("fruit_length_cm", "fruit_width_cm", "fruit_mass_g", "fruit_length_width_ratio")
  fruit <- d$seed_bearing_unit_summary[d$seed_bearing_unit_summary$species_group == "Pumpkin", ]
  fruit_beds <- do.call(rbind, lapply(fruit_traits, function(trait) bed_metric(fruit, trait, "pumpkin_fruit")))
  seed_beds <- do.call(rbind, lapply(unname(a$traits), function(trait) bed_metric(a$seed_beds, trait, "pumpkin_seed")))
  measured <- rbind(arch[names(count)], count, fruit_beds, seed_beds)
  split_key <- with(measured, key(entry_id, season, location, group, metric))
  settings <- do.call(rbind, lapply(split(measured, split_key), function(z) {
    spread <- z$iqr[!is.na(z$iqr)]
    row <- z[1, c(identity[1:5], "group", "metric")]
    row$n_beds <- nrow(z)
    row$n_samples <- sum(z$n)
    row$centre <- median(z$value)
    row$low <- min(z$value)
    row$high <- max(z$value)
    row$n_with_spread <- length(spread)
    row$within <- if (length(spread)) median(spread) else NA_real_
    row$n_seeds <- NA_integer_
    row$within_fruit <- NA_real_
    if (row$group == "pumpkin_seed" && row$season > 1L) {
      f <- a$fruit_seed[a$fruit_seed$bed_id %in% z$bed_id, ]
      row$n_seeds <- sum(f[[paste0(row$metric, "_n_valid")]])
      row$within_fruit <- median(f[[paste0(row$metric, "_iqr")]])
    }
    row
  }))
  out <- list(freeze = release$freeze$version, entries = design$entries,
    labels = as.list(desc$labels), answers = desc$answers,
    availability = d$choice_availability[d$choice_availability$question %in% names(desc$labels), ],
    plants = architecture$plants, organs = a$units, seeds = a$seeds,
    fruit_seed = a$fruit_seed, measured = measured, settings = settings)
  target <- catalogue_build_dir()
  jsonlite::write_json(out, file.path(target, "seed-evidence.json"), digits = NA,
    auto_unbox = TRUE, na = "null")
}

catalogue_post_harvest_evidence <- function() {
  load_project_library()
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  check_freeze(release)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  p <- readRDS("data/interim/tlv_processing_record.rds")
  design <- assemble_design(d)
  desc <- field_descriptor_data(d, p, design, "post_harvest")
  desc$answers$selected <- lapply(desc$answers$selected, I)
  ids <- c("species_group", "entry_name", "entry_id", "season", "location", "bed_id", "block")
  b <- design$beds[, c(ids, "seed_wt_1000", "seeds_per_g")]
  assert(nrow(b) == 702L && all(b$seed_wt_1000 > 0) &&
    isTRUE(all.equal(b$seeds_per_g, 1000 / b$seed_wt_1000)), "Post-harvest mass or reciprocal differs from the freeze.")
  settings <- do.call(rbind, lapply(split(b, with(b, key(entry_id, season, location))), function(z) {
    row <- z[1, ids[1:5]]
    row$n_beds <- nrow(z)
    for (metric in c("seed_wt_1000", "seeds_per_g")) {
      x <- z[[metric]]
      for (stat in c("median", "min", "max")) row[[paste0(metric, "_", stat)]] <- match.fun(stat)(x)
    }
    row
  }))
  a <- desc$answers
  counts <- do.call(rbind, lapply(split(a, with(a, key(entry_name, species_group, season, location, question, state))), function(z) {
    data.frame(z[1, c("entry_name", "species_group", "season", "location", "question", "state")], n_beds = nrow(z))
  }))
  out <- list(freeze = release$freeze$version, entries = design$entries,
    labels = as.list(desc$labels), multiselect = I(desc$multi), answers = a,
    availability = d$choice_availability[d$choice_availability$question %in% names(desc$labels), ],
    beds = b, settings = settings, response_counts = counts)
  target <- catalogue_build_dir()
  jsonlite::write_json(out, file.path(target, "post-harvest-evidence.json"), digits = NA,
    auto_unbox = TRUE, na = "null")
}

catalogue_synthesis_evidence <- function() {
  invisible(Sys.setlocale("LC_CTYPE", if (.Platform$OS.type == "windows") ".UTF-8" else "C.UTF-8"))
  load_project_library()
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  check_freeze(release)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  p <- readRDS("data/interim/tlv_processing_record.rds")
  design <- assemble_design(d)
  env <- expand.grid(location = names(design$sites), season = 1:3, stringsAsFactors = FALSE)
  records <- consistency_records(d, design)
  estimates <- consistency_estimates(records, env)
  profiles <- consistency_descriptors(d, p, design)
  responses <- do.call(rbind, lapply(profiles, `[[`, "answers"))
  responses$selected <- lapply(responses$selected, I)
  descriptor_periods <- do.call(rbind, lapply(profiles, function(x) {
    data.frame(crop = x$crop, question = x$answers$question[1], label = x$label,
      seasons = I(list(x$seasons)), beds = x$n, same_entry = x$same,
      between_entries = x$between, within_setting = x$within)
  }))
  first <- estimates[grepl("^First (female )?flower emergence", estimates$trait), ]
  ranges <- flowering_ranges(first)
  comparison <- c("Germination by last recorded count (%)", "Sampled leaf or leaflet length (cm)", "Mass of 1,000 seeds (g)")
  selected <- rbind(estimates[estimates$trait %in% comparison, ], first)
  site <- do.call(rbind, lapply(seq_len(nrow(selected)), function(i) {
    z <- selected[i, ]
    v <- z$medians[[1]]
    data.frame(z[rep(1L, 3L), c("species_group", "entry_name", "trait")], season = 1:3,
      difference = v[c(1, 3, 5)] - v[c(2, 4, 6)])
  }))
  pilots <- c("Livokoi", "Cucurbita pepo GBK 054190M1")
  pilot_beds <- design$beds[design$beds$entry_name %in% pilots, c("bed_id", "entry_name", "season", "location", "block")]
  stage <- design$assessments[design$assessments$bed_id %in% pilot_beds$bed_id, ]
  out <- list(freeze = release$freeze$version, entries = design$entries, environments = env,
    estimates = estimates, records = records, responses = responses, descriptor_periods = descriptor_periods,
    availability = d$choice_availability[d$choice_availability$offered, ],
    ranges = ranges, site_contrasts = site, nursery = design$batches,
    pilot_beds = pilot_beds, pilot_assessments = stage)
  target <- catalogue_build_dir()
  jsonlite::write_json(out, file.path(target, "synthesis-evidence.json"), digits = NA,
    auto_unbox = TRUE, na = "null")
}

# C209: descriptor recognition uses the recorded frozen plan and the approved
# current editorial plan separately. The default full-build guard stays strict.
descriptor_recognition <- function(profiles, design) {
  full <- Filter(function(x) identical(as.integer(x$seasons), 1:3), profiles)
  screen <- list()
  for (crop in sort(unique(design$entries$species_group), method = "radix")) {
    selected <- Filter(function(x) identical(x$crop, crop), full)
    questions <- sort(vapply(selected, function(x) x$answers$question[1], ""), method = "radix")
    answers <- do.call(rbind, lapply(selected, `[[`, "answers"))
    beds <- design$beds[design$beds$species_group == crop, ]
    assert(!anyDuplicated(with(answers, key(bed_id, question))) &&
      nrow(answers) == nrow(beds) * length(questions), "Incomplete descriptor recognition grid.")
    for (entry in sort(unique(beds$entry_name), method = "radix")) {
      mine <- answers[answers$entry_name == entry, ]
      stable <- questions[vapply(questions, function(q)
        length(unique(mine$state[mine$question == q])) == 1L, TRUE)]
      states <- setNames(vapply(stable, function(q) unique(mine$state[mine$question == q]), ""), stable)
      peers <- beds$bed_id[beds$entry_name != entry]
      matching <- function(qs) {
        hit <- rep(TRUE, length(peers))
        for (q in qs) {
          z <- answers[answers$question == q, ]
          hit <- hit & z$state[match(peers, z$bed_id)] == states[[q]]
        }
        assert(!anyNA(hit), "Missing peer descriptor response.")
        sum(hit)
      }
      minimum <- list()
      if (length(peers)) {
        for (size in 1:2) {
          if (length(stable) < size) next
          minimum <- Filter(function(qs) matching(qs) == 0L, combn(stable, size, simplify = FALSE))
          if (length(minimum)) break
        }
      }
      match_all <- if (length(peers)) matching(stable) else NA_integer_
      minimum_size <- if (length(minimum)) length(minimum[[1]]) else NA_integer_
      assert(!length(peers) || !is.na(minimum_size) || match_all > 0L,
        "A separating combination longer than two descriptors needs explicit review.")
      screen[[length(screen) + 1L]] <- list(crop = crop, entry = entry,
        comparable_questions = length(questions), constant_questions = length(stable),
        minimum_size = minimum_size, matching_other_beds = match_all,
        status = if (!length(peers)) "sole entry" else if (is.na(minimum_size)) "shared" else "separated",
        minimal_combinations = lapply(minimum, function(qs)
          list(questions = unname(as.list(qs)), responses = unname(as.list(states[qs])))))
    }
  }
  assert(length(screen) == 39L && sum(vapply(screen, function(x) identical(x$minimum_size, 1L), TRUE)) == 4L &&
    sum(vapply(screen, function(x) identical(x$minimum_size, 2L), TRUE)) == 9L &&
    sum(vapply(screen, function(x) identical(x$status, "shared"), TRUE)) == 25L &&
    sum(vapply(screen, function(x) identical(x$status, "sole entry"), TRUE)) == 1L,
    "Descriptor recognition coverage differs from the approved result.")
  screen
}

catalogue_descriptor_recognition_evidence <- function() {
  load_project_library()
  target <- catalogue_build_dir()
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  assert(grepl("^[0-9a-f]{40}$", release$freeze$build_commit), "Invalid frozen source commit.")
  frozen_plan <- file.path(target, "frozen-analysis-plan-v1.0.0.md")
  status <- system2("git", c("show", paste0(release$freeze$build_commit, ":docs/analysis-plan.md")),
    stdout = frozen_plan, stderr = file.path(target, "frozen-plan-recovery.log"))
  assert(identical(status, 0L), "Cannot recover the recorded frozen analysis plan from local Git.")
  check_freeze(release, analysis_plan_path = frozen_plan)
  check_hash("docs/analysis-plan.md", "0fbf970d51e3efe6be68466e138118f1bd38ab9a5cbe0a85f062a5fe0884ce2b")
  for (record in release$source_versions) check_hash(record$raw, record$raw_sha256)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  p <- readRDS("data/interim/tlv_processing_record.rds")
  design <- assemble_design(d)
  profiles <- consistency_descriptors(d, p, design)
  screen <- descriptor_recognition(profiles, design)
  responses <- do.call(rbind, lapply(profiles, `[[`, "answers"))
  responses$selected <- lapply(responses$selected, I)
  descriptor_periods <- lapply(profiles, function(x) list(crop = x$crop,
    question = x$answers$question[1], seasons = unname(as.list(x$seasons)),
    entries = x$entries, beds = x$n, within = x$within, same = x$same,
    between = x$between, mode = x$mode))
  assert(length(profiles) == 77L && sum(vapply(profiles, function(x) nrow(x$answers), 0L)) == 5562L,
    "Descriptor source coverage differs from the approved result.")
  jsonlite::write_json(list(freeze = release$freeze$version, R_version = R.version.string,
    frozen_plan_sha256 = release$analysis_plan_sha256,
    current_plan_sha256 = digest::digest(readBin("docs/analysis-plan.md", "raw",
      n = file.info("docs/analysis-plan.md")$size), algo = "sha256", serialize = FALSE),
    descriptor_periods = descriptor_periods, entries = screen, responses = responses,
    availability = d$choice_availability[d$choice_availability$offered, ]),
    file.path(target, "descriptor-recognition-evidence.json"), digits = NA,
    auto_unbox = TRUE, na = "null", pretty = TRUE)
}

# C230: a read-only display export for the local interactive companion.
# The scientific calculations and instrument-choice checks stay in this entry point.
catalogue_web_prototype_evidence <- function() {
  load_project_library()
  target <- catalogue_build_dir()
  release <- jsonlite::read_json("metadata/provenance/tlv_release_manifest.json")
  frozen_plan <- file.path(target, "frozen-analysis-plan-v1.0.0.md")
  status <- system2("git", c("show", paste0(release$freeze$build_commit, ":docs/analysis-plan.md")),
    stdout = frozen_plan, stderr = file.path(target, "frozen-plan-recovery.log"))
  assert(identical(status, 0L), "Cannot recover the recorded frozen analysis plan.")
  check_freeze(release, analysis_plan_path = frozen_plan)
  d <- readRDS("data/processed/tlv_analysis_ready.rds")
  p <- readRDS("data/interim/tlv_processing_record.rds")
  design <- assemble_design(d)
  all_beds <- timing_data(d, design)$beds
  extract_crop <- function(crop) {
    beds <- all_beds[all_beds$species_group == crop, ]
    expected_beds <- switch(crop, Amaranth = 234L, Pumpkin = 90L, Cowpea = 72L, Crotalaria = 72L, `Ethiopian kales` = 18L, `Jute mallow` = 126L, `Spider plant` = 54L, 36L)
    identity <- c("entry_name", "season", "location", "block")
    fields <- c(identity, "sowing_date", "date_first_flower", "date_50_flowering",
      "fruiting_date", "maturity_date", "first_harvest_date", "last_harvest_date",
      "date_first_flower_das", "date_50_flowering_das", "fruiting_date_das", "maturity_date_das",
      "first_harvest_date_das", "last_harvest_date_das", "first_to_50_flowering_days",
      "flowering50_to_fruiting50_days", "fruiting50_to_maturity_days", "first_flower_to_maturity_days",
      "first_flower_to_first_harvest_days", "maturity_to_first_harvest_days", "recorded_harvest_span_days",
      "seed_wt_1000", "seeds_per_g")
    out_beds <- beds[, fields]
    summary_names <- if (crop == "Spider plant") c("leaf_summary", "fruit_slq_summary", "pod_summary", "plant_summary") else if (crop == "Jute mallow") c("leaf_summary", "fruit_slq_summary", "plant_summary") else if (crop == "Ethiopian kales") c("leaf_summary", "stalk_summary", "fruit_slq_summary", "plant_summary", "seed_bearing_unit_summary") else if (crop == "Crotalaria") c("leaf_summary", "pod_summary", "plant_reproductive_summary", "seed_bearing_unit_summary") else if (crop == "Cowpea") c("leaf_summary", "pod_summary", "peduncle_summary", "plant_reproductive_summary") else if (crop == "Amaranth") c("leaf_summary", "plant_summary", "stalk_summary") else if (crop == "Pumpkin")
      c("leaf_summary", "plant_reproductive_summary", "seed_bearing_unit_summary", "seed_summary") else
      c("leaf_summary", "fruit_slq_summary", "plant_summary", "plant_reproductive_summary")
    for (table in summary_names) {
      z <- d[[table]]; z <- z[z$species_group == crop, ]
      ix <- match(beds$bed_id, z$bed_id)
      if (crop == "Spider plant" && table == "pod_summary") {
        assert(nrow(z) == 36L && sum(is.na(ix)) == 18L &&
          all(is.na(ix) == (beds$season == 1L)), "Spider pod dimensions must be absent only in Season 1.")
      } else assert(nrow(z) == expected_beds && !anyNA(ix), paste("Incomplete prototype summary:", crop, table))
      measures <- grep("_(mean|iqr|n_valid)$", names(z), value = TRUE)
      measures <- measures[vapply(z[, measures, drop = FALSE], function(x) any(!is.na(x)), TRUE)]
      out_beds <- cbind(out_beds, z[ix, measures, drop = FALSE])
      if (table == "stalk_summary") out_beds$stalk_measurement_basis <- z$measurement_basis[ix]
      if (table == "seed_summary") out_beds$seed_measurement_basis <- z$measurement_basis[ix]
    }
    assert(nrow(out_beds) == expected_beds && !anyDuplicated(with(out_beds, key(entry_name, season, location, block))),
      paste("Unexpected prototype field grid:", crop))
    for (k in names(out_beds)) if (inherits(out_beds[[k]], "Date")) out_beds[[k]] <- format(out_beds[[k]], "%Y-%m-%d")
    batches <- design$batches[design$batches$species_group == crop, ]
    batch_fields <- setdiff(names(batches), c("species_group", "entry_id", "environment_id", "batch_id"))
    out_batches <- batches[, batch_fields]
    out_batches$sowing_date <- format(out_batches$sowing_date, "%Y-%m-%d")
    days <- merge(d$germination_days, batches[, c("batch_id", "entry_name", "season", "location", "seeds_sown")],
      by = "batch_id", sort = FALSE)
    days <- days[order(days$entry_name, days$season, days$location, days$day), ]
    days$cumulative_percent <- 100 * days$cumulative_germinated / days$seeds_sown
    days <- days[, c("entry_name", "season", "location", "day", "cumulative_germinated", "new_germinated", "cumulative_percent")]
    assert(nrow(batches) == expected_beds / 3L, paste("Unexpected nursery coverage:", crop))
    descriptor <- list()
    for (section in c("vegetative", "inflorescence", "fruit", "seed", "post_harvest")) {
      a <- field_descriptor_data(d, p, design, section)
      z <- a$answers[a$answers$species_group == crop, ]
      for (q in unique(z$question)) {
        w <- z[z$question == q, ]
        assert(nrow(w) == expected_beds, paste("Incomplete descriptor:", crop, q))
        w$selected <- lapply(w$selected, I)
        descriptor[[q]] <- list(label = unname(a$labels[q]), section = section,
          multiple = q %in% a$multi,
          choices = setNames(lapply(1:3, function(season) I(a$options[[key(crop, q, season)]])), as.character(1:3)),
          answers = w[, c(identity, "state", "selected")])
      }
    }
    assert(length(descriptor) == switch(crop, Amaranth = 6L, Pumpkin = 16L, Cowpea = 9L, Crotalaria = 7L, `Ethiopian kales` = 10L, `Jute mallow` = 5L, `Spider plant` = 6L, 12L), paste("Unexpected descriptor coverage:", crop, length(descriptor)))
    samples <- list()
    sample_names <- if (crop == "Spider plant") c("leaf_samples", "fruit_slq_samples", "pod_samples", "plant_samples") else if (crop == "Jute mallow") c("leaf_samples", "fruit_slq_samples", "plant_samples") else if (crop == "Ethiopian kales") c("leaf_samples", "stalk_samples", "fruit_slq_samples", "plant_samples", "seed_bearing_unit_samples") else if (crop == "Crotalaria") c("leaf_samples", "pod_samples", "plant_reproductive_samples", "seed_bearing_unit_samples") else if (crop == "Cowpea") c("leaf_samples", "pod_samples", "peduncle_samples", "plant_reproductive_samples") else if (crop == "Amaranth") c("leaf_samples", "stalk_samples", "plant_samples") else if (crop == "Pumpkin")
      c("leaf_samples", "plant_reproductive_samples", "seed_bearing_unit_samples", "seed_samples", "seed_fruit_summary") else
      c("leaf_samples", "fruit_slq_samples", "plant_samples", "plant_reproductive_samples")
    for (table in sample_names) {
      z <- d[[table]];z <- z[z$species_group == crop, ]
      if (crop == "Pumpkin" && table %in% c("seed_samples", "seed_fruit_summary")) {
        parent <- match(z$parent_fruit_id, d$seed_bearing_unit_samples$sample_id)
        assert(!anyNA(parent) && all(z$bed_id == d$seed_bearing_unit_samples$bed_id[parent]), "Nested seed parent mismatch.")
        z$fruit_position <- d$seed_bearing_unit_samples$sample_position[parent]
      }
      samples[[table]] <- z[, c(identity, intersect("sample_position", names(z)), setdiff(names(z), c(names(d$field_units),
        "sample_id", "sample_position", "bed_id", "batch_id", "entry_id", "environment_id", "parent_fruit_id")))]
    }
    if (crop == "Pumpkin") {
      # Match Figures 146/147: equal-weight mean of three fruit IQRs per bed.
      z <- samples$seed_fruit_summary
      for (trait in c("seed_length_cm", "seed_width_cm", "seed_length_width_ratio")) {
        aggregates <- tapply(z[[paste0(trait, "_iqr")]], with(z, key(entry_name, season, location, block)), mean)
        out_beds[[paste0(trait, "_within_fruit_iqr")]] <- as.numeric(aggregates[with(out_beds, key(entry_name, season, location, block))])
      }
      seed_data(d, design) # Existing nested-pair, equal-fruit weighting and count validator.
    }
    numeric_fields <- names(out_beds)[vapply(out_beds, is.numeric, TRUE)]
    numeric_fields <- setdiff(numeric_fields, c("season", "block"))
    settings <- do.call(rbind, lapply(split(out_beds, with(out_beds, key(entry_name, season, location))), function(z) {
      do.call(rbind, lapply(numeric_fields, function(m) {
        x <- z[[m]];x <- x[!is.na(x)]
        data.frame(z[1, c("entry_name", "season", "location")], metric = m, n = length(x),
          centre = if (length(x)) median(x) else NA_real_, low = if (length(x)) min(x) else NA_real_,
          high = if (length(x)) max(x) else NA_real_)
      }))
    }))
    result <- list(beds = out_beds, batches = out_batches, days = days, descriptors = descriptor,
      samples = samples, settings = settings)
    if (crop %in% c("Jute mallow", "Spider plant")) {
      # Match the governed study-register labels used in the written report.
      labels <- setNames(design$entries$entry_label, design$entries$entry_name)
      display_names <- function(z) {
        z$entry_name <- unname(labels[z$entry_name])
        assert(!anyNA(z$entry_name), paste("Unmapped display name:", crop))
        z
      }
      for (name in c("beds", "batches", "days", "settings")) result[[name]] <- display_names(result[[name]])
      result$samples <- lapply(result$samples, display_names)
      for (q in names(result$descriptors)) result$descriptors[[q]]$answers <- display_names(result$descriptors[[q]]$answers)
    }
    result
  }
  crop_names <- c("African Nightshade", "Amaranth", "Pumpkin", "Cowpea", "Crotalaria", "Ethiopian kales", "Jute mallow", "Spider plant")
  crops <- setNames(lapply(crop_names, extract_crop), crop_names)
  # C239: descriptive synthesis uses the same frozen records and existing R functions.
  labels <- setNames(design$entries$entry_label, design$entries$entry_name)
  public <- function(x) unname(labels[x])
  frame <- function(...) data.frame(..., stringsAsFactors = FALSE)
  summarise_web <- function(rows, keys, metric) {
    do.call(rbind, lapply(split(rows, do.call(key, rows[keys])), function(z) {
      v <- z[[metric]]; v <- v[!is.na(v)]
      frame(z[1, keys, drop = FALSE], n = length(v), value = if(length(v)) median(v) else NA_real_,
        low = if(length(v)) min(v) else NA_real_, high = if(length(v)) max(v) else NA_real_,
        q1 = if(length(v)>1) as.numeric(quantile(v,.25)) else NA_real_,
        q3 = if(length(v)>1) as.numeric(quantile(v,.75)) else NA_real_)
    }))
  }
  nursery <- design$batches
  nursery$crop <- nursery$species_group; nursery$entry <- public(nursery$entry_name)
  nursery$percent <- 100*nursery$final_recorded_germinated/nursery$seeds_sown
  ns <- function(metric) {
    a <- summarise_web(nursery,c("crop","season","location"),metric); a$entry <- "All entries"
    b <- summarise_web(nursery,c("crop","entry","season","location"),metric)
    rbind(a[names(b)],b)
  }
  extent <- ns("percent"); pace <- ns("mean_recorded_germination_day")
  paired <- do.call(rbind,lapply(split(nursery,key(nursery$crop,nursery$entry,nursery$season)),function(z) {
    a <- z[z$location=="Emmaloba",];b <- z[z$location=="Essunza",]
    frame(crop=a$crop,entry=a$entry,season=a$season,value=100*(a$final_recorded_germinated*b$seeds_sown-b$final_recorded_germinated*a$seeds_sown)/(a$seeds_sown*b$seeds_sown))
  }))
  pa <- summarise_web(paired,c("crop","season"),"value");pa$entry <- "All entries"
  pb <- summarise_web(paired,c("crop","entry","season"),"value")
  paired <- rbind(pa[names(pb)],pb)
  ranges <- do.call(rbind,lapply(names(crops),function(crop)do.call(rbind,lapply(unique(crops[[crop]]$beds$entry_name),function(entry) {
    z <- crops[[crop]]$settings;z <- z[z$entry_name==entry & z$metric=="date_first_flower_das",]
    v <- z$centre;assert(length(v)==6L,"First flowering needs six settings.")
    omit <- vapply(seq_along(v),function(i)diff(range(v[-i])),0)
    frame(crop=crop,entry=entry,value=diff(range(v)),reduced=min(omit),earliest=min(v),latest=max(v),omissions=paste(paste(z$location[omit==min(omit)],paste0("Season ",z$season[omit==min(omit)])),collapse="; "))
  }))))
  paired_settings <- function(crop,x,y) {
    z <- crops[[crop]]$beds;out <- list()
    for(entry in unique(z$entry_name))for(season in 1:3){
      a <- z[z$entry_name==entry & z$season==season & z$location=="Emmaloba",]
      b <- z[z$entry_name==entry & z$season==season & z$location=="Essunza",]
      if(!all(c(x,y)%in%names(z))||anyNA(c(a[[x]],a[[y]],b[[x]],b[[y]])))next
      out[[length(out)+1L]] <- frame(crop=crop,entry=entry,season=season,x=median(a[[x]])-median(b[[x]]),y=median(a[[y]])-median(b[[y]]),emm_x=median(a[[x]]),ess_x=median(b[[x]]),emm_y=median(a[[y]]),ess_y=median(b[[y]]))
    };do.call(rbind,out)
  }
  architecture <- do.call(rbind,lapply(c("African Nightshade","Ethiopian kales","Jute mallow"),function(crop)paired_settings(crop,"plant_breadth_cm_mean","plant_height_cm_mean")))
  stalk <- do.call(rbind,lapply(c("Amaranth","Ethiopian kales"),function(crop)paired_settings(crop,"stalk_length_cm_mean","stalk_length_cm_mean")))
  stalk <- stalk[stalk$season>1,];assert(nrow(architecture)==30L && nrow(stalk)==28L,"Paired synthesis coverage differs.")
  measures <- c(Length="leaf_length_cm",Breadth="leaf_width_cm",`Length-to-breadth ratio`="leaf_length_width_ratio")
  leaf_crop <- leaf_partition(d$leaf_samples,measures);leaf_crop$entry <- "All entries"
  leaf_entry <- do.call(rbind,lapply(split(d$leaf_samples,d$leaf_samples$entry_id),function(z){a<-leaf_partition(z,measures);a$entry<-public(z$entry_name[1]);a}))
  leaf <- rbind(leaf_crop,leaf_entry);names(leaf)[names(leaf)=="trait"] <- "measure"
  kales <- d$leaf_samples[d$leaf_samples$species_group=="Ethiopian kales" & !(d$leaf_samples$season==2 & d$leaf_samples$location=="Emmaloba"),]
  sensitivity <- leaf_partition(kales,measures);names(sensitivity)[names(sensitivity)=="trait"]<-"measure";sensitivity$entry<-"All entries";sensitivity$period<-"Omit Season 2 Emmaloba"
  kales_full<-leaf[leaf$crop=="Ethiopian kales" & leaf$entry=="All entries",];kales_full$period<-"All 18 beds"
  sensitivity<-rbind(kales_full,sensitivity[names(kales_full)])
  organ_rows <- function(crop,table,x,y,organ) {
    z <- crops[[crop]]$beds;keep <- !is.na(z[[x]]) & !is.na(z[[y]])
    frame(crop=crop,entry=z$entry_name[keep],season=z$season[keep],location=z$location[keep],block=z$block[keep],x=z[[x]][keep],y=z[[y]][keep],n=z[[sub("_mean$","_n_valid",x)]][keep],organ=organ)
  }
  geometry <- do.call(rbind,lapply(c("African Nightshade","Cowpea","Crotalaria","Ethiopian kales","Pumpkin","Spider plant"),function(crop){
    pre <- if(crop=="Pumpkin")"fruit" else if(crop%in%c("Cowpea","Crotalaria","Spider plant"))"pod" else "fruit_slq"
    organ_rows(crop,NULL,paste0(pre,"_width_cm_mean"),paste0(pre,"_length_cm_mean"),if(crop=="Ethiopian kales")"Silique" else if(crop%in%c("Cowpea","Crotalaria","Spider plant"))"Pod" else "Fruit")
  }))
  masspairs <- do.call(rbind,lapply(c("African Nightshade","Jute mallow","Pumpkin"),function(crop){pre<-if(crop=="Pumpkin")"fruit"else"fruit_slq";organ_rows(crop,NULL,paste0(pre,"_length_cm_mean"),paste0(pre,"_mass_g_mean"),"Fruit")}))
  seed_counts <- do.call(rbind,lapply(c("Crotalaria","Ethiopian kales","Pumpkin"),function(crop){z<-crops[[crop]]$beds;frame(crop=crop,entry=z$entry_name,season=z$season,location=z$location,block=z$block,value=z$seeds_per_reproductive_unit_mean,n=z$seeds_per_reproductive_unit_n_valid)}))
  mass <- do.call(rbind,lapply(names(crops),function(crop){z<-crops[[crop]]$beds;frame(crop=crop,entry=z$entry_name,mass=z$seed_wt_1000,seeds_g=z$seeds_per_g)}))
  mass_stats <- function(metric){a<-summarise_web(mass,"crop",metric);a$entry<-"All entries";b<-summarise_web(mass,c("crop","entry"),metric);rbind(a[names(b)],b)}
  # Integer source numerators keep exact ties separate from rounding artefacts.
  source_values <- function(crop,entry,season,site,metric) {
    z<-crops[[crop]];b<-z$beds; b<-b[b$entry_name==entry & b$season==season & b$location==site,]
    if(metric=="germination"){g<-z$batches;g<-g[g$entry_name==entry & g$season==season & g$location==site,];return(c(g$final_recorded_germinated*100,g$seeds_sown))}
    if(metric=="flowering")return(c(median(b$date_first_flower_das),1))
    if(metric=="mass"){v<-b$seed_wt_1000*1000000;assert(all(abs(v-round(v))<1e-7),"Seed mass source precision changed.");return(c(median(round(v)),1000000))}
    l<-z$samples$leaf_samples;l<-l[l$entry_name==entry & l$season==season & l$location==site,];v<-l$leaf_length_cm*1000000;assert(all(abs(v-round(v))<1e-7),"Leaf source precision changed.")
    means<-vapply(split(round(v),l$block),sum,0);return(c(median(means),10000000))
  }
  site <- do.call(rbind,lapply(names(crops),function(crop)do.call(rbind,lapply(unique(crops[[crop]]$beds$entry_name),function(entry)do.call(rbind,lapply(1:3,function(season)do.call(rbind,lapply(c("germination","flowering","leaf","mass"),function(metric){
    a<-source_values(crop,entry,season,"Emmaloba",metric);b<-source_values(crop,entry,season,"Essunza",metric);numerator<-a[1]*b[2]-b[1]*a[2]
    frame(crop=crop,entry=entry,season=season,metric=metric,value=numerator/(a[2]*b[2]),direction=sign(numerator))
  }))))))))
  assert(nrow(site)==468L && sum(site$direction==0)==5L,"Site-response ties or coverage differ.")
  profiles <- consistency_descriptors(d,p,design)
  periods <- lapply(profiles,function(z)list(crop=z$crop,question=z$answers$question[1],label=z$label,seasons=I(z$seasons),n=z$n,entries=z$entries,within=z$within,same=z$same,between=z$between,mode=z$mode))
  screen <- descriptor_recognition(profiles,design);screen<-lapply(screen,function(z){z$entry<-public(z$entry);z})
  synthesis <- list(nursery_extent=extent,nursery_pace=pace,nursery_difference=paired,flowering_ranges=ranges,stalks=stalk,leaf_parts=leaf,leaf_sensitivity=sensitivity,architecture=architecture,organ_dimensions=geometry,fruit_mass=masspairs,seed_counts=seed_counts,seed_mass=mass_stats("mass"),seeds_per_g=mass_stats("seeds_g"),site_responses=site,descriptor_periods=unname(periods),recognition=screen)
  synthesis <- lapply(synthesis,function(z){if(is.data.frame(z))rownames(z)<-NULL;z})
  counts <- table(design$entries$species_group)
  jsonlite::write_json(list(freeze = release$freeze$version, title = release$title,
    source_rds_sha256 = digest::digest(readBin("data/processed/tlv_analysis_ready.rds", "raw",
      n = file.info("data/processed/tlv_analysis_ready.rds")$size), algo = "sha256", serialize = FALSE),
    roster = design$entries[, c("entry_name", "entry_label", "species_group")],
    crop_counts = as.list(counts), crops = crops, synthesis = synthesis),
    file.path(target, "web-prototype-evidence.json"), auto_unbox = TRUE, digits = NA, na = "null", pretty = FALSE)
}

if (sys.nframe() == 0L) {
  args <- commandArgs(TRUE)
  if (identical(args, "--web-prototype-evidence")) catalogue_web_prototype_evidence()
  else if (identical(args, "--descriptor-recognition-evidence")) catalogue_descriptor_recognition_evidence()
  else if (identical(args, "--germination-evidence")) catalogue_germination_evidence()
  else if (identical(args, "--vegetative-evidence")) catalogue_vegetative_evidence()
  else if (identical(args, "--inflorescence-evidence")) catalogue_inflorescence_evidence()
  else if (identical(args, "--fruit-evidence")) catalogue_fruit_evidence()
  else if (identical(args, "--seed-evidence")) catalogue_seed_evidence()
  else if (identical(args, "--post-harvest-evidence")) catalogue_post_harvest_evidence()
  else if (identical(args, "--synthesis-evidence")) catalogue_synthesis_evidence()
  else if (!length(args)) main()
  else stop(paste("Unknown catalogue command. Use no arguments, --germination-evidence, --vegetative-evidence,",
    "--inflorescence-evidence, --fruit-evidence, --seed-evidence, --post-harvest-evidence, --synthesis-evidence, --web-prototype-evidence or --descriptor-recognition-evidence."), call. = FALSE)
}
